import {mkdirSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'

export function screenshotDir(suite){
 const dir=process.env.SNAP_DIR||join(tmpdir(),'ECFL','screenshots',suite)
 mkdirSync(dir,{recursive:true})
 return dir
}
