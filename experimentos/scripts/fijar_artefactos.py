"""Mantenimiento del manifiesto, con versiones y SHA256 de orígenes oficiales.

No se ejecuta durante una campaña. Cambiar el manifiesto requiere revisar el diff.
"""
from __future__ import annotations
import hashlib
import json
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'TesisEnergyLab/0.1'}), timeout=120).read()


def main():
    artifacts = {}
    choices = {
        'java': ('adoptium/temurin21-binaries', 'latest', 'OpenJDK21U-jdk_x64_windows_hotspot_', '.zip'),
        'jdbc': ('microsoft/mssql-jdbc', 'latest', 'mssql-jdbc-', '.jre11.jar'),
        'jdbc_auth': ('microsoft/mssql-jdbc', 'latest', 'mssql-jdbc_auth', '.zip'),
        'ycsb': ('brianfrankcooper/YCSB', 'tags/0.17.0', 'ycsb-jdbc-binding-', '.tar.gz'),
    }
    metadata = {}
    for name, (repo, release, prefix, suffix) in choices.items():
        key = repo + release
        if key not in metadata: metadata[key] = json.loads(fetch(f'https://api.github.com/repos/{repo}/releases/{release}'))
        data = metadata[key]
        asset = next(x for x in data['assets'] if x['name'].startswith(prefix) and x['name'].endswith(suffix))
        declared = asset.get('digest')
        checksum = declared.removeprefix('sha256:') if declared else hashlib.sha256(fetch(asset['browser_download_url'])).hexdigest()
        artifacts[name] = {'version': data['tag_name'], 'name': asset['name'], 'url': asset['browser_download_url'],
                           'sha256': checksum, 'publisher_digest': bool(declared)}
    for name, version, url in (
        ('python', '3.14.6', 'https://www.python.org/ftp/python/3.14.6/python-3.14.6-amd64.exe'),
        ('jdbc_source', '0.17.0', 'https://raw.githubusercontent.com/brianfrankcooper/YCSB/0.17.0/jdbc/src/main/java/site/ycsb/db/JdbcDBClient.java'),
        ('odbc', '18.7.1.1', 'https://download.microsoft.com/download/d624e1c6-293b-4d6f-91b8-6e515a5d6a77/amd64/1033/msodbcsql.msi'),
    ):
        content = fetch(url)
        artifacts[name] = {'version': version, 'name': url.rsplit('/', 1)[-1], 'url': url,
                           'sha256': hashlib.sha256(content).hexdigest(), 'publisher_digest': False}
    output = REPO / 'experimentos/configuracion/software.lock.json'
    output.write_text(json.dumps({'schema_version': 1, 'python_version': '3.14.6', 'architecture': 'windows-x64',
                                 'artifacts': artifacts}, indent=2) + '\n', encoding='utf-8')
    print(output)


if __name__ == '__main__': main()
