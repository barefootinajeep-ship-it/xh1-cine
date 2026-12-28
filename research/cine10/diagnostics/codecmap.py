import json
from pathlib import Path
root=Path('../v6/source/catalog')
page=root/'soc/xpp/blocks/block-fffcc000.json'
assert not page.exists()
desc={'$schema':'https://fujimod.com/schemas/soc-block.schema.json','schema':1,'id':'block-fffcc000','base':0xfffcc000,'size':4096,'kind':'imaging-controller','interrupts':[{'output':'interrupt','line':137}]}
page.write_text(json.dumps(desc,indent=2)+'\n')
p=root/'bodies/xh1/body.json'
s=p.read_text().replace('''          "block_id": "h264-encoder",''','''          "block_id": "block-fffcc000",
          "device": {
            "model": "register_block",
            "idle_bits": [],
            "basis": "X-H1 2.15 movie codec. Observe the control, DMA and status words on the movie library interface independently of the H.264 input engine.",
            "order": 75
          }
        },
        {
          "block_id": "h264-encoder",''')
p.write_text(s)
