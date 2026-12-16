"""Build a collaborative ink wall from public, opt-in GitHub issues."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import re
import urllib.request
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
COLORS={'purple':'#9747FF','pink':'#FF3CAC','cyan':'#35E7FF','orange':'#FF7849','lime':'#D6FF55'}
MAX_MARKS=64


def select_marks(issues,blocked=()):
    found={}
    for issue in sorted(issues,key=lambda i:i.get('number',0),reverse=True):
        match=re.fullmatch(r'INK / (purple|pink|cyan|orange|lime)',issue.get('title',''))
        user=issue.get('user') or {}
        identity=user.get('id')
        login=user.get('login','')
        if (not match or 'pull_request' in issue or user.get('type')!='User'
            or type(identity) is not int or identity<=0 or identity in blocked
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}',login)
            or issue.get('locked') or issue.get('state_reason')=='not_planned'):
            continue
        if identity not in found:
            found[identity]={'id':identity,'login':login,'color':match[1],'issue':issue['number']}
        if len(found)==MAX_MARKS:break
    return list(reversed(list(found.values())))


def fetch_issues(repository,token):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repository):
        raise ValueError('Invalid repository name')
    items=[]
    for page in range(1,6):
        url=f'https://api.github.com/repos/{repository}/issues?state=all&sort=created&direction=desc&per_page=100&page={page}'
        req=urllib.request.Request(url,headers={'Authorization':f'Bearer {token}','Accept':'application/vnd.github+json','User-Agent':'hiba-visitor-ink','X-GitHub-Api-Version':'2022-11-28'})
        with urllib.request.urlopen(req,timeout=30) as response:batch=json.load(response)
        if not isinstance(batch,list):raise ValueError('Unexpected GitHub response')
        items.extend(batch)
        if len(batch)<100:break
    return items


def render(marks,out):
    title=ImageFont.load_default(size=36)
    small=ImageFont.load_default(size=14)
    frames=[]
    for frame in range(24):
        im=Image.new('RGB',(960,248),'#09090D');d=ImageDraw.Draw(im)
        phase=frame*math.tau/24
        d.text((28,32),'LEAVE A MARK.',font=title,fill='#F2EDFF')
        d.text((30,86),f'{len(marks):02d} VISITOR COLOURS',font=small,fill='#35E7FF')
        d.text((30,118),'PICK AN INK. MAKE IT YOURS.',font=small,fill='#B6ACC9')
        points=[]
        for i in range(90):
            x=i*4.3;y=184+16*math.sin(i*.1+phase)+8*math.sin(i*.24-phase)
            points.append((x,y))
        d.line(points,fill='#5425C7',width=14)
        d.line([(x,y-4) for x,y in points],fill='#9747FF',width=2)
        for i in range(MAX_MARKS):
            x=470+(i%8)*61;y=31+(i//8)*27
            d.ellipse((x-2,y-2,x+2,y+2),outline='#352C47')
        for i,mark in enumerate(marks):
            seed=hashlib.sha256(str(mark['id']).encode()).digest()
            x=470+(i%8)*61+(seed[0]%9-4)
            y=31+(i//8)*27
            points=[]
            for j in range(12):
                a=j*math.tau/12+.12*math.sin(phase+i)
                radius=5+seed[j]%7
                points.append((x+radius*math.cos(a),y+radius*.7*math.sin(a)))
            d.polygon(points,fill=COLORS[mark['color']])
        if not marks:d.text((30,217),'FIRST COLOUR IS YOURS.',font=small,fill='#F2EDFF')
        frames.append(im)
    palette=frames[0].quantize(colors=64)
    frames=[f.quantize(palette=palette,dither=Image.Dither.NONE) for f in frames]
    out.parent.mkdir(parents=True,exist_ok=True)
    frames[0].save(out,save_all=True,append_images=frames[1:],duration=120,loop=0,optimize=True,disposal=1)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--fetch',action='store_true');args=parser.parse_args()
    state=ROOT/'data/visitor-ink.json'
    if args.fetch:
        block_path=ROOT/'data/ink-blocklist.json'
        blocked=json.loads(block_path.read_text()) if block_path.exists() else []
        marks=select_marks(fetch_issues(os.environ['GITHUB_REPOSITORY'],os.environ['GITHUB_TOKEN']),blocked)
    else:
        marks=json.loads(state.read_text()) if state.exists() else []
    render(marks,ROOT/'assets/visitor-ink.gif')
    state.parent.mkdir(exist_ok=True)
    state.write_text(json.dumps(marks,indent=2)+'\n',encoding='utf-8')
    print(f'Visitor wall rendered with {len(marks)} real marks.')


if __name__=='__main__':main()
