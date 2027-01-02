import type {RelationOverviewData} from '../../../frontend/dashboard/statistics/types'
export const sample:RelationOverviewData={patients:48,files:216,rows:[
 {id:'report-image',from:'报告',to:'图片',level:'file',confirmed:94,pending:12},
 {id:'report-report',from:'报告',to:'报告',level:'file',confirmed:48,pending:9},
 {id:'image-lesion',from:'图片',to:'病灶',level:'content',confirmed:36,pending:7},
 {id:'lesion-specimen',from:'病灶',to:'标本',level:'content',confirmed:31,pending:6},
 {id:'specimen-result',from:'标本',to:'病理结果',level:'content',confirmed:35,pending:8}
]}
