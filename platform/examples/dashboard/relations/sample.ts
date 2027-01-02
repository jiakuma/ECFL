import type {GraphData,Node,Relation} from '../../../frontend/dashboard/relations/types'
const nodes:Node[]=[
 {id:'patient',kind:'patient',title:'张明',subtitle:'P-001-00000001',x:85,y:350,fields:[['系统患者号','P-001-00000001'],['姓名','张明'],['性别','男'],['出生日期','1968-03-12']]},
 {id:'endo',kind:'exam',title:'内镜检查',subtitle:'2027-01-01',x:280,y:265,fields:[['检查号','ENDO-2027-001'],['检查日期','2027-01-01'],['检查科室','内镜中心']]},
 {id:'ct',kind:'exam',title:'CT 检查',subtitle:'2027-01-03',x:280,y:515,fields:[['检查号','CT-2027-001'],['检查日期','2027-01-03'],['检查科室','影像科']]},
 {id:'endo-report',kind:'report',title:'内镜检查报告',subtitle:'PDF',x:490,y:105,exam:'endo',fields:[['文件名称','内镜检查报告.pdf'],['检查号','ENDO-2027-001']],source:'endo-report'},
 {id:'images-a',kind:'image',title:'病灶 A 图片',subtitle:'3 张图片',x:490,y:270,exam:'endo',fields:[['文件名称','内镜图片01—03.png'],['检查关联','已关联'],['病灶关联','已关联']],source:'images-a'},
 {id:'images-b',kind:'image',title:'病灶 B 图片',subtitle:'3 张图片',x:490,y:435,exam:'endo',fields:[['文件名称','内镜图片04—06.png'],['检查关联','已关联'],['病灶关联','已关联']],source:'images-b'},
 {id:'image-7',kind:'image',title:'内镜图片 7',subtitle:'病灶未关联',x:490,y:605,exam:'endo',fields:[['文件名称','内镜图片07.png'],['检查关联','已关联'],['病灶关联','未关联']],source:'image-7'},
 {id:'lesion-a',kind:'lesion',title:'病灶 A',subtitle:'距门齿 28 cm',x:680,y:250,exam:'endo',deep:true,fields:[['病灶编号','A'],['位置','距门齿 28 cm'],['内镜描述','黏膜粗糙，局部发红']],source:'endo-report'},
 {id:'lesion-b',kind:'lesion',title:'病灶 B',subtitle:'距门齿 35 cm',x:680,y:440,exam:'endo',deep:true,fields:[['病灶编号','B'],['位置','距门齿 35 cm'],['内镜描述','局部黏膜异常，活检送病理']],source:'endo-report'},
 {id:'sample-a',kind:'specimen',title:'标本瓶 1',subtitle:'取自病灶 A',x:870,y:250,exam:'endo',deep:true,fields:[['标本编号','S01'],['取材部位','食管 28 cm 处'],['来源病灶','病灶 A']],source:'collection'},
 {id:'sample-b',kind:'specimen',title:'标本瓶 2',subtitle:'取自病灶 B',x:870,y:440,exam:'endo',deep:true,fields:[['标本编号','S02'],['取材部位','食管 35 cm 处'],['来源病灶','病灶 B']],source:'collection'},
 {id:'result-a',kind:'result',title:'高级别上皮内瘤变',subtitle:'标本 1 病理结果',x:1060,y:250,exam:'endo',deep:true,fields:[['病理诊断','高级别上皮内瘤变'],['对应标本','S01'],['报告日期','2027-01-04']],source:'pathology'},
 {id:'result-b',kind:'result',title:'鳞癌',subtitle:'标本 2 病理结果',x:1060,y:440,exam:'endo',deep:true,fields:[['病理诊断','鳞状细胞癌'],['对应标本','S02'],['报告日期','2027-01-04']],source:'pathology'},
 {id:'path-report',kind:'report',title:'病理诊断报告',subtitle:'包含 2 个标本',x:1060,y:605,exam:'endo',deep:true,fields:[['文件名称','病理诊断报告.pdf'],['病理号','PATH-2027-001'],['报告日期','2027-01-04']],source:'pathology'},
 {id:'ct-report',kind:'report',title:'CT 检查报告',subtitle:'PDF',x:550,y:410,exam:'ct',fields:[['文件名称','CT检查报告.pdf'],['检查号','CT-2027-001']],source:'ct-report'},
 {id:'ct-series',kind:'image',title:'CT 影像序列',subtitle:'12 张切片',x:550,y:600,exam:'ct',fields:[['序列编号','CT-SERIES-001'],['切片数量','12'],['检查关联','已关联']],source:'ct-report'}
]
const relations:Relation[]=[]
function link(id:string,from:string,to:string,label:string,evidence:string[],source?:string,confirmed=true){relations.push({id,from,to,label,evidence,source,confirmed})}
link('patient-endo','patient','endo','接受检查',['系统患者号一致，检查归属于该患者。'])
link('patient-ct','patient','ct','接受检查',['系统患者号一致，检查归属于该患者。'])
for(const to of ['endo-report','images-a','images-b','image-7'])link('exam-'+to,'endo',to,to==='endo-report'?'形成':'包含',['内镜检查号均为 ENDO-2027-001。','来源清单确认文件属于本次检查。'],'endo-report')
for(const letter of ['a','b']){
 const name=letter.toUpperCase(),bottle=letter==='a'?'1':'2',site=letter==='a'?'28':'35'
 link('image-lesion-'+letter,'images-'+letter,'lesion-'+letter,'展示',['原件图片标记为病灶 '+name+'。','内镜报告记载病灶 '+name+' 位于距门齿 '+site+' cm。'],'endo-report')
 link('lesion-sample-'+letter,'lesion-'+letter,'sample-'+letter,'取材',['取材记录明确：病灶 '+name+' 对应标本瓶 '+bottle+'。','病理申请单中的取材部位与标本编号一致。'],'collection')
 link('sample-result-'+letter,'sample-'+letter,'result-'+letter,'对应结果',['病理报告按标本 '+bottle+' 分别记载诊断结果。','标本编号与取材记录一致。'],'pathology')
 link('result-report-'+letter,'result-'+letter,'path-report','记载于',['结果引用病理报告 PATH-2027-001 的标本 '+bottle+' 诊断段落。'],'pathology')
}
link('image7-candidate','image-7','lesion-b','候选关系',['图片属于本次内镜检查。','图片位置与病灶 B 相近，但没有明确病灶标记，需核对原件。'],'image-7',false)
link('exam-ct-report','ct','ct-report','形成',['检查号均为 CT-2027-001。'],'ct-report')
link('exam-ct-series','ct','ct-series','包含',['DICOM 检查标识与 CT 报告一致。'],'ct-report')
export const sample:GraphData={patient:'张明',number:'P-001-00000001',nodes,relations}
