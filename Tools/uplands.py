"""Four landform-specific crowns; Camphor A + B are reused from the main bank.
See Reports/山麓与水岸.md for reference species and the distant-canopy approximation.
"""
from arboretum import TreeSpec, build as generate
RIDGE={'香樟 A':'Tree_Camphor_A','香樟 B':'Tree_Camphor_B','木荷':'Tree_Schima_A',
       '枫香':'Tree_Sweetgum_A','马尾松 A':'Tree_MassonPine_A','马尾松 B':'Tree_MassonPine_B'}
def specs():
    return [
     TreeSpec('MassonPine','A',36881,12.826,.184,5.24,1.04,69.,.81,1.08,.94,21,.89,'spire',(7,7,12,12,7),.249),
     TreeSpec('MassonPine','B',2371,11.927,.212,5.77,.996,73.,.98,1.05,.98,29,.91,'pine',(12,7,7,12),.292),
     TreeSpec('Schima','A',8654,9.6,.186,6.52,1.04,47.,.946,1.10,1.00,24,.96,'upright',(2,0,2,1,2,0),.211),
     TreeSpec('Sweetgum','A',91368,9.31,.174,6.78,.98,53.,1.17,1.03,.99,20,.93,'upright',(1,1,3,1,0),.225)]
def build(collection,folder):
    return {s.name:generate(collection,folder,s) for s in specs()}
