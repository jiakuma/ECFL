import {Columns2,Columns3,Rows2,Square,LayoutGrid,PanelsLeftBottom,LayoutDashboard,PanelLeftOpen,PanelLeftClose,Grid2X2,
 File,FileText,Files,FileImage,FilePlus2,FolderOpen,Download,ArrowLeft,ArrowRight,ChevronLeft,ChevronRight,RotateCw,RotateCcw,X,
 Link2,Unlink2,Pin,PinOff,ArrowLeftRight,Move,AlignVerticalJustifyCenter,Lock,Unlock,SlidersHorizontal,
 Plus,Check,Trash2,Layers,Copy,GripVertical,ChevronDown,ChevronUp,
 ZoomIn,ZoomOut,Maximize,Minimize,Expand,Shrink,Scan,ScanLine,Search,Hand,
 Sparkles,Bookmark,Quote,MessageSquare,Lightbulb,ScanText} from 'lucide'
export const icons={Columns2,Columns3,Rows2,Square,LayoutGrid,PanelsLeftBottom,LayoutDashboard,PanelLeftOpen,PanelLeftClose,Grid2X2,
 File,FileText,Files,FileImage,FilePlus2,FolderOpen,Download,ArrowLeft,ArrowRight,ChevronLeft,ChevronRight,RotateCw,RotateCcw,X,
 Link2,Unlink2,Pin,PinOff,ArrowLeftRight,Move,AlignVerticalJustifyCenter,Lock,Unlock,SlidersHorizontal,
 Plus,Check,Trash2,Layers,Copy,GripVertical,ChevronDown,ChevronUp,
 ZoomIn,ZoomOut,Maximize,Minimize,Expand,Shrink,Scan,ScanLine,Search,Hand,
 Sparkles,Bookmark,Quote,MessageSquare,Lightbulb,ScanText}
export function icon(name,size=18){
 return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[name].map(([tag,attrs])=>'<'+tag+' '+Object.entries(attrs).map(([k,v])=>k+'="'+v+'"').join(' ')+'/>').join('')}</svg>`
}
export const button=(action,name,title,label='',opts='')=>`<button type="button" data-act="${action}" aria-label="${title}" title="${title}" ${opts}>${name?icon(name):''}${label}</button>`
