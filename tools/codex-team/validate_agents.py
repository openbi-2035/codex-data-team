import argparse
import json
import re
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROLES = ('analyst', 'architect', 'engineer', 'quality', 'operations')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_scope(path):
    text = path.read_text()
    fixed_scope = r'(?i)(?:project_id|workspace_id|tenant_id|access_key_id)\s*=\s*["\x27]?[a-z0-9_]{4,}'
    require(not re.search(fixed_scope, text, re.IGNORECASE), path.name + ' 含专项业务或平台参数')


def check(root):
    base = root / '.codex'
    check_scope(root / 'AGENTS.md')
    check_scope(base / 'config.toml')
    config = tomllib.loads((base / 'config.toml').read_text())
    agents = config['agents']
    require(agents['enabled'] is True, 'enabled')
    require(agents['max_threads'] == 2 and agents['max_depth'] == 1, '并发或深度')
    result = {}
    for role in ROLES:
        entry = agents[role]
        path = base / entry['config_file']
        require(path.resolve() == base / 'agents' / f'{role}.toml', role)
        check_scope(path)
        data = tomllib.loads(path.read_text())
        mode = 'workspace-write' if role == 'engineer' else 'read-only'
        require(data['sandbox_mode'] == mode, role + ' 文件访问')
        prompt = data['developer_instructions']
        for clause in [entry['description'], 'AGENTS.md', '不启动更多子代理', 'handoff-template.md', '不得读取或输出凭证']:
            require(clause and clause in prompt, role + ' 指令或描述缺失')
        result[role] = mode
    return result


def loaded():
    process = subprocess.Popen(['codex', 'app-server'], cwd=ROOT, text=True,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    requests = [
        ('initialize', {'clientInfo': {'name': 'warehouse_check', 'version': '1.0'}}),
        ('config/read', {'cwd': str(ROOT), 'includeLayers': True})
    ]
    try:
        for num, (method, params) in enumerate(requests, 1):
            process.stdin.write(json.dumps(dict(id=num, method=method, params=params)) + '\n')
            process.stdin.flush()
            for line in process.stdout:
                response = json.loads(line)
                if response.get('id') == num:
                    require('result' in response, method + ' 未成功')
                    break
            else:
                raise RuntimeError(method)
        agents = response['result']['config']['agents']
        for role in ROLES:
            value = agents[role]
            expected = ROOT / '.codex' / 'agents' / f'{role}.toml'
            require(Path(value['config_file']).resolve() == expected, role + ' 注册路径')
            require(value['description'] in expected.read_text(), role + ' 注册描述')
        threads = agents.get('max_concurrent_threads_per_session', agents.get('max_threads'))
        require(agents.get('enabled') is True and threads == 2 and agents['max_depth'] == 1, '加载并发限制')
        return dict(roles=ROLES, threads=threads, depth=agents['max_depth'])
    finally:
        process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--runtime', action='store_true')
    args = parser.parse_args()
    report = {'static': check(ROOT)}
    if args.runtime:
        report['config/read'] = loaded()
    print(json.dumps(report, indent=2))
