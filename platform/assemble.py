"""Build exactly the selected modules. Only trusted source directories can be selected."""
import hashlib, json, subprocess, sys, shutil, os
from pathlib import Path
root = Path(__file__).resolve().parent
# Separate build caches for independent checkouts and local users.
cache = Path(os.environ.get('LOCALAPPDATA') or Path.home()/'.cache')
checkout = hashlib.sha256(os.fsencode(root)).hexdigest()[:16]
DIST = cache.resolve()/'ECFL'/'builds'/checkout/'dist'

def assemble(names):
    imports, entries, extensions, tabs, workspaces = [], [], [], [], []
    for name in dict.fromkeys(names):
        if not name.isidentifier():
            raise ValueError(name)
        info = json.loads((root/'modules'/name/'manifest.json').read_text('utf8'))
        if info['id'] != name:
            raise ValueError(name)
        imports.append(f"import view_{name} from '../modules/{name}/View.vue'")
        if info.get('workspace'):
            imports.append(f"import workspace_{name} from '../modules/{name}/Workspace.vue'")
            workspaces.append("{..."+json.dumps(info['workspace'])+",view:workspace_"+name+"}")
        if info.get('tab'):
            tabs.append("{id:'"+name+"',label:"+json.dumps(info['label'])+",view:view_"+name+"}")
            continue
        if info.get('extends')=='patient.detail.v1':
            extensions.append('view_'+name)
        if info.get('panel')=='patient.detail.v1':
            imports.append(f"import panel_{name} from '../modules/{name}/PatientPanel.vue'")
            extensions.append('panel_'+name)
        entries.append(f"{{id:'{name}',label:{json.dumps(info['label'])},view:view_{name}}}")
    code = "\n".join(imports) + "\nexport const installed: {id:string,label:string,view:import('vue').Component}[] = [" + ",".join(entries) + "]\n"
    code += "export const patientPanels:import('vue').Component[] = [" + ",".join(extensions) + "]\n"
    code += "export const patientTabs:{id:string,label:string,view:import('vue').Component}[] = [" + ",".join(tabs) + "]\n"
    code += "export const workspaces:{org:string,label:string,view:import('vue').Component}[] = [" + ",".join(workspaces) + "]\n"
    (root/'frontend/installed.ts').write_text(code, 'utf8')
    if DIST.resolve() != DIST or DIST.resolve().is_relative_to(root.parent):
        raise RuntimeError('Invalid ECFL build directory')
    subprocess.run([shutil.which('npm.cmd') or shutil.which('npm'), 'run', 'build','--',
                    '--outDir',str(DIST),'--emptyOutDir'], cwd=root, check=True)
    (DIST/'modules.json').write_text(json.dumps(list(dict.fromkeys(names))), 'utf8')

if __name__ == '__main__':
    assemble(sys.argv[1:])
