"""Records the Tamil reading of the guides that have a script in tamil/scripts/.

A script: first line the page path, then one line a paragraph, "start of the English paragraph || Tamil".

  record.py plan           list the scripts without an up-to-date recording
  record.py run SHARD OF   record this machine's share into out/, checking every sentence by ear (speech recognition)
  record.py join           move the finished recordings to the top folder and update index.json
"""
import sys,os,json,re,subprocess,hashlib,glob,shutil,time
S='tamil/scripts/'
# the voice Pet chose: Indic Parler-TTS, Jaya
VOICE="Jaya speaks with a clear, natural voice at a moderate pace, with a calm and slightly expressive tone. The recording is of very high quality, with the speaker's voice sounding very clear and very close up, and no background noise."
TONE,NEAR=1.0,.9 # every sentence is made on its own, so takes whose pitch is far from the voice's usual one are not used (semitones above 200 Hz)
RULES='2' # change this to record everything again
CLEAR=13 # a take is clear when the checker mishears less than this percentage of its letters
sents=lambda t:[s.strip() for s in re.findall(r'[^.!?]+[.!?]*',t) if s.strip()]
C=lambda s:re.sub(r'[^\u0b80-\u0bff]','',s)
def load(f,d):return json.load(open(f)) if os.path.exists(f) else d
def script(n):
    L=open(S+n+'.txt',encoding='utf8').read().strip().split('\n');return L[0],[l.split(' || ') for l in L[1:]]
digest=lambda n:hashlib.sha1(RULES.encode()+open(S+n+'.txt','rb').read()).hexdigest()[:12]
def plan():
    I=load('index.json',{});todo=[]
    for f in sorted(glob.glob(S+'*.txt')):
        n=os.path.basename(f)[:-4];u,P=script(n)
        if I.get(u)==n and load(n+'.json',{}).get('h')==digest(n):continue
        todo.append((-sum(len(C(t)) for _,t in P),n))
    k=min(18,len(todo));print(len(todo),'to record:',[n for _,n in sorted(todo)])
    json.dump([n for _,n in sorted(todo)],open('todo.json','w'))
    if os.environ.get('GITHUB_OUTPUT'):open(os.environ['GITHUB_OUTPUT'],'a').write('shards='+json.dumps(list(range(k)))+f'\nof={k}\n')
def voice():
    import numpy as np,onnxruntime as ort
    from tokenizers import Tokenizer
    from phoonnx.engines.indic_parler import IndicParlerAdapter
    o=ort.SessionOptions();o.intra_op_num_threads=4;o.enable_cpu_mem_arena=False;P='model/voice/'
    s=lambda f:ort.InferenceSession(P+f,o,providers=['CPUExecutionProvider'])
    a=IndicParlerAdapter();a.text_encoder=s('text_encoder.onnx');a.decode_session=s('decoder_decode.onnx')
    a._decode_inputs={i.name for i in a.decode_session.get_inputs()};a._decode_outputs=[x.name for x in a.decode_session.get_outputs()]
    a.dac_decoder=s('dac_decoder.onnx');T=Tokenizer.from_file(P+'tokenizer.json');a.description_tokenizer=Tokenizer.from_file(P+'description_tokenizer.json');pre=s('decoder_prefill.onnx')
    h,m=a.encode_description(VOICE)
    def say(t,seed):return a.decode_audio(a.generate_codes(np.array([T.encode(t).ids],np.int64),h,m,pre,1500,True,.7,50,np.random.default_rng(seed)))
    return say
def ear():
    import torch,soxr
    from transformers import WhisperProcessor,WhisperForConditionalGeneration
    torch.set_num_threads(4);p=WhisperProcessor.from_pretrained('model/ear');m=WhisperForConditionalGeneration.from_pretrained('model/ear',dtype=torch.float32).eval()
    g=m.generation_config;g.forced_decoder_ids=g.suppress_tokens=g.begin_suppress_tokens=None
    def ed(a,b):
        r=list(range(len(b)+1))
        for i,x in enumerate(a,1):
            q=[i]
            for j,y in enumerate(b,1):q.append(min(q[-1]+1,r[j]+1,r[j-1]+(x!=y)))
            r=q
        return r[-1]
    def off(y,t):
        i=p(soxr.resample(y,44100,16000),sampling_rate=16000,return_tensors='pt').input_features
        with torch.no_grad():o=m.generate(i,decoder_input_ids=torch.tensor([[50258,50287,50359,50363]]),max_new_tokens=220)
        w=p.decode(o[0],skip_special_tokens=True);c=C(t);return 100*ed(c,C(w))/len(c),w
    return off
def pitch(y):
    import numpy as np,parselmouth
    p=parselmouth.Sound(np.asarray(y,'float64'),44100).to_pitch(.01,100,500).selected_array['frequency'];p=p[p>0]
    return 12*np.log2(np.median(p)/200) if len(p)>15 else TONE
def run(k,of):
    import numpy as np,soundfile as sf
    say=voice();off=ear();sr=44100;t0=time.time();os.makedirs('out',exist_ok=True)
    for n in json.load(open('todo.json'))[k::of]:
        if time.time()-t0>4*3600:print('Time is up, the rest is for the next run');break
        u,P=script(n);o=[];s=[];p=[];t=0;unclear=0;H=[]
        for i,(e,ta) in enumerate(P):
            p.append(e);X=sents(ta)
            for j,x in enumerate(X):
                c=len(C(x));best=None
                for seed in range(12): # a good take ends by itself, speaks 9 to 18 letters a second, is understood and keeps the tone
                    y=np.asarray(say(x,7000+i*100+j*10+seed),'float32').reshape(-1);d=len(y)/sr;z=np.nonzero(np.abs(y)>.01)[0]
                    if not len(z) or d>16.5:continue
                    pace=abs(c/d-13.5);h=pitch(y);far=max(0,abs(h-TONE)-(NEAR if c>=25 else 2*NEAR))
                    if best and far>1:continue
                    er,w=off(y,x);bad=er+max(0,pace-(4.2 if c>=30 else 8))*10+far*30+(CLEAR if far else 0)
                    if best is None or bad<best[0]:best=(bad,y,z,er,w,h)
                    if bad<CLEAR or c<15 and seed>=3:break
                if best is None:sys.exit(f'NO TAKE {n} {i} {j}: {x}')
                _,y,z,er,w,h=best;H.append(h)
                if best[0]>=CLEAR:unclear+=1;print(f'UNCLEAR {n} {i} {j} {er:.0f}% tone {h-TONE:+.1f} | {x} | {w}',flush=True)
                y=y[max(0,z[0]-1500):z[-1]+3000].copy();y*=.09/np.sqrt((y**2).mean());y[:400]*=np.linspace(0,1,400);y[-400:]*=np.linspace(1,0,400)
                s.append([round(t/sr,2),i,x]);g=np.zeros(int(sr*(.75 if j==len(X)-1 else .35)),'float32');o+=[y,g];t+=len(y)+len(g)
        sf.write('t.wav',np.clip(np.concatenate(o),-1,1),sr)
        subprocess.run(['ffmpeg','-loglevel','error','-y','-i','t.wav','-af','loudnorm=I=-16:TP=-1.5','-ar','44100','-ac','1','-b:a','64k','out/'+n+'.mp3'],check=True)
        json.dump({'u':u,'h':digest(n),'p':p,'s':s},open('out/'+n+'.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
        print(f'DONE {n}: {t/sr:.0f} s, {len(s)} sentences, {unclear} unclear, biggest tone step {max(abs(a-b) for a,b in zip(H,H[1:]+H[-1:])):.1f}, {time.time()-t0:.0f} s since the start',flush=True)
def join():
    I=load('index.json',{})
    for f in sorted(glob.glob('out/*.json')):
        n=os.path.basename(f)[:-5];shutil.copy(f,n+'.json');shutil.copy('out/'+n+'.mp3',n+'.mp3');I[json.load(open(f,encoding='utf8'))['u']]=n;print('added',n)
    json.dump(I,open('index.json','w'),indent=1)
if __name__=='__main__':{'plan':plan,'join':join}[sys.argv[1]]() if len(sys.argv)<3 else run(int(sys.argv[2]),int(sys.argv[3]))
