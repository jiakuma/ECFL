import type {RoseItem} from '../../frontend/dashboard/rose'
const names=['内镜','病理','检验','CT','手术','出院','随访','问卷','治疗记录','内镜关键帧','CT 切片']
const values=[18,12,25,6,8,5,4,3,7,21,6]
export const roseExample:RoseItem[]=names.map((name,i)=>({id:name,name,value:values[i],group:i<4||i>=9?'检查、检验与影像':'病历与记录'}))
