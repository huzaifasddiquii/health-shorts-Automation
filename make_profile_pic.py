# Dr. Nimbu ki profile pic banata hai (Instagram/YouTube ke liye). Run: python make_profile_pic.py
import os, requests, base64
env={}
for l in open('.env'):
    if '=' in l and not l.startswith('#'):
        k,v=l.strip().split('=',1); env[k]=v.strip().strip('"').strip("'")
acc,tok=env['CF_ACCOUNT_ID'],env['CF_API_TOKEN']
url=f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-2-klein-9b"
base=("Pixar-style 3D animated character portrait, the exact same doctor character from the reference image: "
 "a cute cheerful doctor whose head is a bright yellow lemon, round glasses, white doctor coat, stethoscope around neck. "
 "Head and shoulders, perfectly centered, facing camera, big friendly smile, %s. "
 "Plain solid %s background, soft studio lighting, high detail, clean, no text, no letters, no watermark, "
 "square profile picture, subject fits inside a circle crop with space around the head.")
vars=[("giving a thumbs up","bright mint green"),("waving hello with one hand","sky blue"),("arms crossed confidently","warm orange")]
for i,(pose,bg) in enumerate(vars,1):
    files={'prompt':(None,base%(pose,bg)),'width':(None,'1024'),'height':(None,'1024'),
           'input_image_0':('host.jpg',open('assets/host.jpg','rb'),'image/jpeg')}
    r=requests.post(url,headers={'Authorization':'Bearer '+tok},files=files,timeout=120)
    j=r.json()
    img=(j.get('result') or {}).get('image')
    if not img: print(i,r.status_code,str(j)[:300]); continue
    open(f'assets/profile/dr_nimbu_profile_{i}.jpg','wb').write(base64.b64decode(img)); print(i,"saved -> assets/profile/dr_nimbu_profile_%d.jpg"%i)
