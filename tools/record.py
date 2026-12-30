"""Records the English reading of every guide on speedynotes.in.

  record.py plan            fetch all posts, list the ones without a recording in todo.json
  record.py run SHARD OF    record this machine's share into out/
  record.py join            move everything recorded into en/ and update en.json
"""
import sys,os,json,re,subprocess,hashlib,glob,shutil,time,unicodedata
# Blogger's own public feed of the blog. The feed at www.speedynotes.in is behind Cloudflare, which turns GitHub's machines away.
FEED='https://www.blogger.com/feeds/6255401563157961933/posts/default?redirect=false&alt=json&max-results=150&start-index='
# pages that are not guides to listen to: lists, exam papers, exercises, legal pages, full texts
SKIP=re.compile(r'syllabus|privacy policy|disclaimer|terms and cond|answer key|\bsem(ester)?\b|^\s*study guide|- study guide|multiple choice|mcq|quiz|exercise|spot the error|letter writing|dialogue writing|ugc net|about us|contact|- text\s*$',re.I)
LONGEST=20000
FIX={'Maugham':'Mawm'} # names the voice gets wrong, written as they sound
R={'I':1,'II':2,'III':3,'IV':4,'V':5,'VI':6,'VII':7,'VIII':8,'IX':9,'X':10,'XI':11,'XII':12};N='First Second Third Fourth Fifth Sixth Seventh Eighth Ninth Tenth'.split()
name=lambda u:'en/'+re.sub(r'^/(\d+)/(\d+)/(.*)\.html$',r'\3-\1\2',u)
digest=lambda b:hashlib.sha1('\n'.join(b).encode()).hexdigest()[:12]
def say(t):
    t=unicodedata.normalize('NFKC',t).replace('\u2019',"'").replace('\u2018',"'").replace('\u201c','"').replace('\u201d','"').replace('&',' and ')
    for a,b in FIX.items():t=re.sub(r'\b'+a+r'\b',b,t)
    t=re.sub(r'\b(Edward|Henry|Richard|James|George|Charles|Elizabeth|William|Philip|Louis)( |-)(II|III|IV|V|VI|VII|VIII)\b',lambda m:m[1]+' the '+N[R[m[3]]-1],t)
    t=re.sub(r'\b(Act|Scene|Part|Chapter|Book|Canto|Stanza|Section|Unit|Volume|ACT|SCENE|PART|CHAPTER)( |-|: )(I{1,3}|IV|VI{0,3}|IX|XI{0,2}|X)\b',lambda m:m[1].title()+' '+str(R[m[3]]),t)
    t=re.sub(r'https?://\S+','',t);t=re.sub(r'\s*[/|\\]\s*',', ',t);t=re.sub(r'[\[\]{}<>~^=]',' ',t);t=re.sub(r'\s*--+\s*|\s+-\s+',', ',t)
    return re.sub(r'\s+',' ',t).strip()
def load(f,d):return json.load(open(f)) if os.path.exists(f) else d
def plan():
    o=[];i=1
    while True:
        r=subprocess.run(['curl','-sSfL','--retry','4',FEED+str(i)],capture_output=True,text=True)
        if r.returncode:sys.exit('Could not read the site: '+r.stderr)
        e=json.loads(r.stdout)['feed'].get('entry',[])
        if not e:break
        for x in e:o.append({'u':'/'+[l['href'] for l in x['link'] if l['rel']=='alternate'][0].split('/',3)[3],'t':x['title']['$t'],'c':x['content']['$t']})
        i+=len(e)
    json.dump(o,open('posts.json','w'));subprocess.run(['node','tools/walk.mjs'],check=True)
    I=load('en.json',{});todo=[]
    for x in json.load(open('blocks.json')):
        t='\n'.join(x['b']);n=len(t)
        if not 900<n<=LONGEST or SKIP.search(x['t']) or len(re.findall(r'\b[A-Da-d]\)',t))>12 or len(re.findall('[\u0b80-\u0bff]',t))>50:continue
        h=load(I[x['u']]+'.json',{}).get('h') if x['u'] in I else None
        if x['u'] in I and h in (None,digest(x['b'])):continue # recorded, and the text has not changed since
        todo.append(x)
    todo.sort(key=lambda x:-len(''.join(x['b'])));json.dump(todo,open('todo.json','w'))
    c=sum(len(''.join(x['b'])) for x in todo);n=min(16,-(-c//60000)) if todo else 0
    print(len(o),'posts,',len(todo),'to record,',c,'letters,',n,'machines')
    if os.environ.get('GITHUB_OUTPUT'):open(os.environ['GITHUB_OUTPUT'],'a').write('shards='+json.dumps(list(range(n)))+f'\nof={n}\n')
def run(k,of):
    import numpy as np,soundfile as sf
    from kokoro_onnx import Kokoro
    np.savez('v.npz',af_heart=np.fromfile('model/af_heart.bin','float32').reshape(-1,1,256));K=Kokoro('model/model.onnx','v.npz');sr=24000;t0=time.time();os.makedirs('out/en',exist_ok=True)
    for x in json.load(open('todo.json'))[k::of]:
        if time.time()-t0>5*3600:print('Time is up, the rest is for the next run');break
        a=time.time();o=[];s=[];p=[];t=0;n=name(x['u']);bad=0
        for l in x['b']:
            y=say(l)
            if not re.search('[A-Za-z0-9]',y):continue
            if y[-1] not in '.!?':y+='.'
            try:w,_=K.create(y,voice='af_heart',speed=.95,lang='en-us')
            except Exception as e:bad+=1;print('SKIPPED A LINE',x['u'],repr(e)[:90],y[:60]);continue
            z=np.nonzero(np.abs(w)>.008)[0]
            if not len(z):continue
            w=w[max(0,z[0]-800):z[-1]+2000];s.append([round(t/sr,2),len(p)]);p.append(l[:60]);g=np.zeros(int(sr*(.6 if len(l)>70 else .45)),'float32');o+=[w,g];t+=len(w)+len(g)
        if not o or bad>2:print('NOT RECORDED',x['u']);continue
        sf.write('t.wav',np.clip(np.concatenate(o),-1,1),sr)
        subprocess.run(['ffmpeg','-loglevel','error','-y','-i','t.wav','-af','loudnorm=I=-16:TP=-1.5','-ar','24000','-ac','1','-b:a','32k','out/'+n+'.mp3'],check=True)
        json.dump({'u':x['u'],'h':digest(x['b']),'p':p,'s':s},open('out/'+n+'.json','w'),ensure_ascii=False,separators=(',',':'))
        print(n,round(t/sr),'s, took',round(time.time()-a),'s',flush=True)
def join():
    I=load('en.json',{});os.makedirs('en',exist_ok=True);c=0
    for f in sorted(glob.glob('out/en/*.json')):
        u=json.load(open(f))['u'];n=name(u)
        for e in ('.mp3','.json'):shutil.copy('out/'+n+e,n+e)
        I[u]=n;c+=1
    json.dump(I,open('en.json','w'),indent=1);print(c,'added,',len(I),'in all')
if __name__=='__main__':{'plan':plan,'join':join}[sys.argv[1]]() if len(sys.argv)<3 else run(int(sys.argv[2]),int(sys.argv[3]))
