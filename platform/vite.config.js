import vue from '@vitejs/plugin-vue'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {createHash} from 'node:crypto'

// Direct Vite builds must not replace the assembled application and module list.
const checkout=createHash('sha256').update(process.cwd()).digest('hex').slice(0,16)
export default {plugins:[vue()],build:{outDir:join(tmpdir(),'ECFL','vite',checkout)}}
