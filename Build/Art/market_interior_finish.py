"""Rectify four original empty shop interiors into a reusable finish for recessed rear walls."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[2]
signed=root/"ExternalArt/ConceptArt/NorthBridge/ModelInputs/FoldedMarketArcade.png"
photo=np.array(Image.open(signed).convert("RGB"))
regions=[[(252,615),(479,654),(478,747),(253,728)],
         [(262,938),(513,963),(501,1098),(263,1138)],
         [(282,191),(487,262),(483,335),(283,264)],
         [(469,648),(643,695),(635,767),(468,751)]]
size=1024;atlas=np.zeros((size*2,size*2,3),np.uint8)
target=np.float32([(0,0),(size-1,0),(size-1,size-1),(0,size-1)])
for k,corners in enumerate(regions):
    matrix=cv2.getPerspectiveTransform(np.float32(corners),target)
    wall=cv2.warpPerspective(photo,matrix,(size,size),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REFLECT)
    y=(k//2)*size;x=(k%2)*size;atlas[y:y+size,x:x+size]=wall
Image.fromarray(atlas).save(root/"ExternalArt/NorthBridge/MarketBackwalls.png",compress_level=7)
