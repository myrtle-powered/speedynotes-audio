// Reads posts.json, writes blocks.json: the text of every post in reading order, split exactly as the website splits it.
import fs from 'fs';import {JSDOM} from 'jsdom';
var BLK=/^(P|DIV|H[1-6]|LI|UL|OL|TABLE|TBODY|TR|TD|TH|BLOCKQUOTE|SECTION|ARTICLE|PRE|HR|DL|DT|DD|FIGURE|CENTER)$/,SKIP='.msg,.qcard,.bt,.promo,.ad,.lis,.sn-tamil,script,style,noscript,iframe,ins,button,select,[hidden]';
  var blocks=function(root){var o=[],c=null,nl=0,ln=0,push=function(){if(c){c.t=c.t.replace(/[\u200b-\u200d\ufeff*_#•●▪►➤]+/g,' ').replace(/\s+/g,' ').replace(/ ([,.;:!?])/g,'$1').trim();if(/[A-Za-z0-9\u0b80-\u0bff]/.test(c.t))o.push(c)}c=null;nl=ln=0};
   (function w(n,bp){for(var x=n.firstChild;x;x=x.nextSibling){if(x.nodeType==3){if(!x.data.trim()){if(c)c.t+=' ';continue}if(!c)c={t:'',a:x,p:bp,n:0};var s=x.data.replace(/\s+/g,' ');c.t+=s;c.z=x;c.n+=s.replace(/ /g,'').length;ln+=s.length;nl=0}
     else if(x.nodeType==1&&!x.matches(SKIP)){if(x.tagName=='BR'){if(c&&(++nl>1||ln>90&&/[.!?\u0964][”"’')\]]*\s*$/.test(c.t)))push();else if(c){c.t+=ln<70&&!/[.,;:!?]\s*$/.test(c.t)?', ':' ';ln=0}}else if(BLK.test(x.tagName)){push();w(x,x);push()}else w(x,bp)}}})(root,root);push();
   o.forEach(function(b){if(b.p.textContent.replace(/\s/g,'').length<=b.n+2)b.e=b.p});return o};
const P=JSON.parse(fs.readFileSync('posts.json','utf8'));
fs.writeFileSync('blocks.json',JSON.stringify(P.map(x=>{const w=new JSDOM('<!doctype html><body>'+x.c.replace(/\[author\][\s\S]{1,600}?\[\/author\]/gi,' ').replace(/\[btn[\s\S]*?\[\/btn\]|\[btn[\s\S]*?btn\]|\[alert[^\]]*\][\s\S]*?\[\/alert[^\]]*\]|\[\/?[a-z][\w-]*\]/g,' ')).window;const b=blocks(w.document.body).map(y=>y.t);w.close();return{u:x.u,t:x.t.trim(),b}})));
