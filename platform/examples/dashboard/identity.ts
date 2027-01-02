import {createApp} from 'vue'
import IdentityFlow from '../../frontend/dashboard/IdentityFlow.vue'
document.body.style.cssText='background:#f1f5fa;margin:0;min-height:100vh;display:grid;place-items:center'
document.getElementById('app')!.style.width='min(1220px,calc(100vw - 32px))'
createApp(IdentityFlow,{counts:[103,44,145],patients:6,received:292}).mount('#app')
