"""Instala binarios portables del perfil servidor, verificando el manifiesto."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def download(asset, cache):
    target=cache/asset['name']; cache.mkdir(parents=True,exist_ok=True)
    if target.exists():
        if sha(target)!=asset['sha256']:raise RuntimeError('Descarga existente con hash distinto: '+target.name)
        return target
    partial=target.with_suffix(target.suffix+'.part')
    with urllib.request.urlopen(urllib.request.Request(asset['url'],headers={'User-Agent':'TesisEnergyLab/0.1'}),timeout=180) as response,partial.open('wb') as stream:
        shutil.copyfileobj(response,stream)
    if sha(partial)!=asset['sha256']:raise RuntimeError('Hash incorrecto: '+target.name)
    os.replace(partial,target)
    return target


def ensure_safe(base, name):
    destination=(base/name).resolve()
    if not destination.is_relative_to(base.resolve()):raise RuntimeError('Ruta fuera del archivo permitido.')


def install(root):
    root=Path(root).resolve()
    marker=json.loads((root/'tesis-energy-lab.json').read_text(encoding='utf-8-sig'))
    if marker['application']!='tesis-energy-lab':raise RuntimeError('Raíz no administrada.')
    lock=json.loads((REPO/'experimentos/configuracion/software.lock.json').read_text(encoding='utf8'))
    tools=root/'herramientas'; cache=root/'descargas'; tools.mkdir(exist_ok=True)
    receipt=tools/'instalacion.json'
    if receipt.exists():
        old=json.loads(receipt.read_text(encoding='utf8'))
        if old['lock_sha256']!=sha(REPO/'experimentos/configuracion/software.lock.json'):raise RuntimeError('Cambió el lock: preparar una nueva raíz para otra versión.')
        for relative,checksum in old['files'].items():
            if sha(tools/relative)!=checksum:raise RuntimeError('Cambió un binario instalado: '+relative)
        print('Herramientas ya verificadas.');return
    for key in ('java','ycsb','jdbc','jdbc_auth','jdbc_source'):
        asset=lock['artifacts'][key]; path=download(asset,cache)
        print('Verificado:',asset['name'],flush=True)
        if key=='java':
            unpack=tools/'java_unpack';unpack.mkdir(exist_ok=True)
            with zipfile.ZipFile(path) as archive:
                for name in archive.namelist():ensure_safe(unpack,name)
                archive.extractall(unpack)
            source=next(p for p in unpack.iterdir() if p.is_dir() and (p/'bin/java.exe').exists())
            if (tools/'java').exists():raise RuntimeError('Java parcial: usar una nueva raíz en vez de sobrescribirla.')
            source.rename(tools/'java')
        elif key=='ycsb':
            unpack=tools/'ycsb_unpack';unpack.mkdir(exist_ok=True)
            with tarfile.open(path,'r:gz') as archive:
                for member in archive.getmembers():
                    ensure_safe(unpack,member.name)
                    if not member.isfile() and not member.isdir():raise RuntimeError('No se admiten enlaces en el TAR.')
                archive.extractall(unpack,filter='data')
            source=next(p for p in unpack.iterdir() if p.is_dir() and (p/'lib').exists())
            if (tools/'ycsb').exists():raise RuntimeError('YCSB parcial: usar una nueva raíz.')
            source.rename(tools/'ycsb')
        elif key=='jdbc':
            (tools/'jdbc').mkdir(exist_ok=True);shutil.copy2(path,tools/'jdbc'/path.name)
        elif key=='jdbc_auth':
            (tools/'auth').mkdir(exist_ok=True)
            with zipfile.ZipFile(path) as archive:
                names=[n for n in archive.namelist() if ('x64' in n or 'amd64' in n) and n.endswith('.dll')]
                if len(names)!=1:raise RuntimeError('DLL nativa x64 ambigua.')
                (tools/'auth'/Path(names[0]).name).write_bytes(archive.read(names[0]))
    source=cache/lock['artifacts']['jdbc_source']['name']
    before='final String[] urlArr = urls.split(";");'
    after='final String[] urlArr = sqlserver ? new String[] { urls } : urls.split(";");'
    text=source.read_text(encoding='utf8')
    if text.count(before)!=1:raise RuntimeError('La fuente JDBC no coincide con el parche revisado.')
    build=tools/'compilacion_jdbc';build.mkdir(exist_ok=True)
    patched_source=build/'JdbcDBClient.java';patched_source.write_text(text.replace(before,after),encoding='utf8')
    javac=tools/'java/bin/javac.exe'
    subprocess.run([str(javac),'-encoding','UTF-8','-source','8','-target','8','-cp',str(tools/'ycsb/lib/*'),'-d',str(build),str(patched_source)],check=True)
    original=next((tools/'ycsb/lib').glob('jdbc-binding-*.jar'))
    classes={p.relative_to(build).as_posix():p.read_bytes() for p in build.rglob('*.class')}
    if 'site/ycsb/db/JdbcDBClient.class' not in classes:raise RuntimeError('No se compiló el binding.')
    patched=tools/'jdbc-binding-sqlserver.jar'
    with zipfile.ZipFile(original) as old,zipfile.ZipFile(patched,'w',compression=zipfile.ZIP_DEFLATED) as new:
        for item in old.infolist():
            if item.filename not in classes:new.writestr(item,old.read(item))
        for name,data in classes.items():new.writestr(name,data)
    critical=[tools/'java/bin/java.exe',patched,*list((tools/'ycsb/lib').glob('*.jar')),
              *list((tools/'jdbc').glob('*.jar')),*list((tools/'auth').glob('*.dll'))]
    report={'lock_sha256':sha(REPO/'experimentos/configuracion/software.lock.json'),
            'patch':{'reason':'Conservar propiedades separadas por punto y coma en URL SQL Server.',
                     'source_sha256':sha(source),'patched_source_sha256':sha(patched_source),
                     'original_jar_sha256':sha(original),'patched_jar_sha256':sha(patched)},
            'files':{p.relative_to(tools).as_posix():sha(p) for p in critical}}
    receipt.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print('Herramientas portables instaladas; manifiesto:',receipt)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--root',required=True)
    install(parser.parse_args().root)
