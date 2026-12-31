import csv,json,re,zipfile,xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from pathlib import Path
import numpy as np
from nltk.tokenize import sent_tokenize
from scipy.spatial.distance import jensenshannon
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from sentence_transformers import SentenceTransformer

work=Path(__file__).resolve().parent
repo=Path.home()/'Media-Analysis'
out=Path('outputs/publisher_expansion/share')
out.mkdir(parents=True,exist_ok=True)
index=json.loads((work/'pasted_article_index.json').read_text())
spans={
 'New York Times':[(18,67),(25,55),(21,43),(25,100),(25,32),(22,82),(21,50),(21,53),(22,37),(21,90),(22,48),(19,32),(18,44),(21,39),(22,78),(21,48),(25,49),(19,136),(24,83)],
 'Washington Post':[(27,62),(23,63),None,None,None,(27,54),(22,44),(23,69),(25,60),(26,48),(20,58),(18,36),(27,76),(27,57),(23,67),(19,61),(27,47),(29,52),(27,49)]}
windows=['W1','W2','W3','W4','W5']
audit=[]
articles=json.loads((repo/'codex/paragraph_analysis/articles_processed.json').read_text())
articles=[dict(outlet=r['outlet'],window=r['window'],raw_content=r['raw_content']) for r in articles if r['outlet'] in ('CBS News','Fox News')]
for (publisher,rows),filename in zip(index.items(),['nyt.docx','wapo.docx']):
 with zipfile.ZipFile(work/filename) as z: root=ET.fromstring(z.read('word/document.xml'))
 ns={'w':root.tag.split('}')[0][1:]}
 ps=[s for p in root.findall('.//w:p',ns) if (s:=''.join(t.text or '' for t in p.findall('.//w:t',ns)).strip())]
 for r,span in zip(rows,spans[publisher]):
  b=ps[r['first_paragraph']-1:r['last_paragraph']]
  date=r['url_date']; window=r['candidate_window']
  status='outside study windows' if not window else 'live blog excluded' if not span else 'included'
  basis=''
  if span:
   start,end=span
   found=[]
   for p in b[1:start]:
    match=re.match(r'^(?:(Published|Updated)\s+)?([A-Za-z]+)\.? (\d{1,2}), (20\d{2})',p)
    if match:
     kind,month,day,year=match.groups()
     stamp=datetime.strptime(f'{month[:3]} {day} {year}','%b %d %Y').date().isoformat()
     found.append((kind,stamp))
   if any(day==date and kind!='Updated' for kind,day in found):
    basis='URL and displayed publication date match'
   elif found and all(kind=='Updated' and stamp>=date for kind,stamp in found):
    status='publication date unverified'
    basis='Only a later update date appears in pasted header'
    if found[0][1]==date:
     status='included'; basis='URL and displayed update date match; publication date not independently displayed'
    elif window:
     # Keep URL-dated articles where the pasted update remains in the same window.
     bounds=['2023-04-01','2023-10-07','2024-04-17','2024-05-16','2024-12-01','2025-06-01']
     k=windows.index(window)
     if all(bounds[k]<=stamp<bounds[k+1] for _,stamp in found):
      status='included'; basis='URL date and displayed update date fall in the same window'
   else:
    status='publication date unverified'
   clean=[]
   skip=False
   for i,p in enumerate(b[start:end],start):
    if p in ('Editors’ Picks','Skip to end of carousel','Skip to end of carousel.'):
     skip=True
    if skip:
     if p in ('Advertisement','End of carousel','End of carousel.'): skip=False
     continue
    if p.startswith(('Get concise answers','Want to stay updated','Visual Investigations','Listen to this article','See more of our coverage','Add The New York Times','Are you a college student?')): continue
    if p in ('Advertisement','SKIP ADVERTISEMENT','Return to menu','Image','Credit...'): continue
    if (i>start and b[i-1] in ('Image','Credit...')) or (i+1<end and b[i+1]=='Credit...'): continue
    if len(p.split())<7: continue
    clean.append(p)
   if status=='included':
    assert len(clean)>=3, (publisher,date)
    articles.append(dict(outlet=publisher,window=window,raw_content='\n\n'.join(clean)))
  audit.append(dict(publisher=publisher,url=r['url'],url_date=date,window=window,status=status,date_evidence=basis))
def write(name,headers,rows):
 with (out/name).open('w',newline='') as f:
  w=csv.writer(f,lineterminator="\n");w.writerow(headers);w.writerows(rows)
write('source_audit.csv',list(audit[0]),[r.values() for r in audit])
analyzer=SentimentIntensityAnalyzer()
model_path=Path.home()/'.cache/huggingface/hub/models--sentence-transformers--all-mpnet-base-v2/snapshots/e8c3b32edf5434bc2275fc9bab85f82640a19130'
model=SentenceTransformer(str(model_path),device='cpu')
labels=['negative','neutral','positive']
data={}
for publisher in dict.fromkeys(a['outlet'] for a in articles):
 groups=[]; means=[]; props=[]
 for window in windows:
  group=[a for a in articles if a['outlet']==publisher and a['window']==window]
  sentences=[s for a in group for p in a['raw_content'].split('\n\n') for s in sent_tokenize(p)]
  counts=Counter()
  for s in sentences:
   v=analyzer.polarity_scores(s)['compound']
   counts['negative' if v<=-.05 else 'positive' if v>=.05 else 'neutral']+=1
  proportions=np.array([counts[l]/len(sentences) for l in labels]) if sentences else None
  props.append(proportions)
  if sentences:
   e=model.encode(sentences,normalize_embeddings=True,show_progress_bar=False)
   mean=e.mean(axis=0,dtype=np.float64)
   means.append(mean/np.linalg.norm(mean))
  else: means.append(None)
  modes=' / '.join(l for l in labels if counts[l]==max(counts.values())) if sentences else ''
  groups.append(dict(window=window,articles=len(group),sentences=len(sentences),mode=modes,**{f'{l}_proportion':float(proportions[i]) if sentences else '' for i,l in enumerate(labels)}))
 slug=publisher.lower().replace(' ','_')
 entry={'counts':groups}
 write(slug+'_window_proportions.csv',list(groups[0]),[r.values() for r in groups])
 for metric,vs in [('cosine',means),('vader',props)]:
  rows=[]
  for i,a in enumerate(vs):
   row={'Window':windows[i]}
   for j,b in enumerate(vs):
    row[windows[j]]='' if a is None or b is None else (1.0 if i==j else float(np.clip(a@b,-1,1))) if metric=='cosine' else float(jensenshannon(a,b,base=2))
   rows.append(row)
  entry[metric]=rows
  write(slug+'_'+metric+'.csv',['Window',*windows],[r.values() for r in rows])
 data[publisher]=entry
 print(publisher,[(r['articles'],r['sentences']) for r in groups],flush=True)
(out/'results.json').write_text(json.dumps(data,indent=2)+'\n')
