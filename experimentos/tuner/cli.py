from __future__ import annotations
import argparse
import copy
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

from .common import REPO, LabError, load_config, read_json, root_path, source_fingerprint, write_json
from . import runner


def main(argv=None):
    parser=argparse.ArgumentParser(description='Laboratorio de SQL Server y energía; desarrollo o servidor.')
    parser.add_argument('--config',required=True)
    parser.add_argument('action',choices=['doctor','sensor','crear-datos','calibrar','planificar','ejecutar','optimizar','simular','confirmar','analizar','validar','configurar','calificar'])
    parser.add_argument('--name',default='piloto')
    parser.add_argument('--kind',choices=['baseline','ofat'],default='baseline')
    parser.add_argument('--method',choices=['ga','aleatorio'],default='ga')
    parser.add_argument('--workloads',nargs='+',default=list('ABCDEF'))
    parser.add_argument('--repetitions',type=int,default=3)
    parser.add_argument('--session-minutes',type=float,default=180)
    parser.add_argument('--recommendations',nargs='*',default=[])
    parser.add_argument('--records',type=int)
    parser.add_argument('--operations',type=int)
    parser.add_argument('--warmup',type=int)
    parser.add_argument('--threads',type=int)
    parser.add_argument('--reset-dataset',action='store_true')
    parser.add_argument('--retry-failed',action='store_true')
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args(argv)
    try:
        if not args.name or any(c not in 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-' for c in args.name):raise LabError('Nombre de campaña inválido.')
        if args.session_minutes<=0 or args.repetitions<1:raise LabError('Duración y repeticiones deben ser positivas.')
        cfg=load_config(args.config)
        action=args.action
        if action=='validar':
            return subprocess.call([sys.executable,'-m','unittest','discover','-s',str(REPO/'experimentos/tests'),'-v'],cwd=REPO/'experimentos')
        if action=='configurar':
            for arg,key in ((args.records,'records'),(args.operations,'operations'),(args.warmup,'warmup_operations'),(args.threads,'threads')):
                if arg is not None:
                    if arg<1:raise LabError('Los valores deben ser positivos.')
                    cfg['workload'][key]=arg
            write_json(args.config,{k:v for k,v in cfg.items() if not k.startswith('_')})
            result={'status':'configuration_saved','file':args.config,'workload':cfg['workload']}
        elif action=='doctor':result=runner.doctor(cfg)
        elif action=='sensor':result=runner.probe(cfg,args.execute)
        elif action=='crear-datos':result=runner.create_dataset(cfg,args.execute,args.reset_dataset)
        elif action=='calibrar':result=runner.calibrate(cfg,args.name,args.workloads,args.execute)
        elif action=='planificar':
            plan=runner.make_plan(cfg,args.kind,args.workloads,args.repetitions,synthetic=cfg['profile']=='desarrollo')
            output=root_path(cfg,'planes',args.name+'.json')
            if output.exists():raise LabError('El plan ya existe; usar otro nombre.')
            write_json(output,plan);result={'plan':str(output),'tasks':len(plan['tasks']),'synthetic':plan['synthetic']}
        elif action=='ejecutar':result=runner.execute_plan(cfg,root_path(cfg,'planes',args.name+'.json'),args.execute,args.session_minutes,args.retry_failed)
        elif action in ('optimizar','simular'):
            synthetic=action=='simular'
            if synthetic:
                cfg=copy.deepcopy(cfg)
                cfg['search']['active_genes']=list(cfg['search']['levels'])[:5]
            result=runner.run_search(cfg,args.name,args.method,args.workloads,synthetic,args.execute,args.session_minutes,args.retry_failed)
        elif action=='confirmar':
            if not args.recommendations:raise LabError('Indicar los nombres de las campañas con recomendaciones.')
            synthetic=cfg['profile']=='desarrollo'
            plan=runner.make_plan(cfg,'baseline',args.workloads,args.repetitions,synthetic)
            candidates=[plan['baseline']]
            for name in args.recommendations:
                rec=read_json(root_path(cfg,'simulaciones' if synthetic else 'resultados',name,'recommendation.json'))
                if rec['synthetic']!=synthetic or rec['workloads']!=args.workloads:raise LabError('Recomendación de otro contexto o cobertura.')
                if not synthetic and rec['identity']!=plan['identity']:raise LabError('La recomendación real pertenece a otro entorno o dataset.')
                if synthetic and rec['identity']['source_fingerprint']!=plan['identity']['source_fingerprint']:raise LabError('La recomendación sintética se generó con otro código.')
                if rec['best']['candidate'] not in candidates:candidates.append(rec['best']['candidate'])
            import random
            tasks=[{'candidate':c,'workload':w,'repetition':rep+1,'kind':'confirmation'} for rep in range(args.repetitions) for c in candidates for w in args.workloads]
            random.Random(cfg['search']['seed']+1).shuffle(tasks)
            for i,task in enumerate(tasks):task['task_id']=f'{i+1:05d}'
            plan['tasks']=tasks;plan['kind']='confirmation';plan['source_campaigns']=args.recommendations
            path=root_path(cfg,'planes',args.name+'.json')
            if path.exists():raise LabError('El plan de confirmación ya existe.')
            write_json(path,plan);result={'plan':str(path),'tasks':len(tasks),'synthetic':synthetic}
        elif action=='analizar':
            result=runner.summarize(cfg,root_path(cfg,'simulaciones' if cfg['profile']=='desarrollo' else 'resultados',args.name))
        elif action=='calificar':
            data=runner.dataset_info(cfg)
            result={'approved':False,'context':{'source':source_fingerprint(),'dataset_sha256':data['sha256'],
                    'node':platform.node(),'workload':cfg['workload'],'active_genes':cfg['search']['active_genes']},
                    'evidence':{'stability':'PENDIENTE','parameter_applicability':'PENDIENTE','energy_validation':'PENDIENTE','dataset_pressure':'PENDIENTE'}}
            path=root_path(cfg,cfg['protocol']['qualification_file'])
            if path.exists():raise LabError('Ya existe una calificación; no se sobrescribe.')
            write_json(path,result)
            result={'template':str(path),'approved':False,'note':'Revisar evidencias reales antes de aprobar y cambiar protocol.stage.'}
        print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
        return 0
    except KeyboardInterrupt:
        print('Interrumpido; resultados y fallos conservados. Se intentó restaurar la configuración.',file=sys.stderr);return 130
    except Exception as error:
        print(type(error).__name__+': '+str(error),file=sys.stderr);return 2


if __name__=='__main__':sys.exit(main())
