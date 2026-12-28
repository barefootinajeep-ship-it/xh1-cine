"""Button sequences and independent expectations for the X-H1 R4 checks."""
TESTS={
    # Keys, seconds, virtual scene or menu path, expected movie preset, cinema indicator
    'scope':('uo',10,'chart','scope',True),
    'exit-50':('uo',1,'switch50','dci50',False),
    'dci-50':('b',1,'direct50','dci50',False),
    'dci-100':('ub',1,'other','dci24',False),
    'uhd-30':('do',1,'bars','uhd30',False),
    'uhd-24':('ddo',1,'bars','uhd24',False),
    'full-hd':('o',1,'bars','fhd60',False),
    'exit-uhd':('uo,ddo',1,'bars','uhd30',False),
    'cancel':('ub',0,'movie','fhd60',False),
    'same-base':('o',0,'direct50','scope',True),
    'same-return':('uo',0,'return50','dci50',False),
    'cancel-base':('uo',0,'cancelbase','scope',True),
    'cycle':('do,do,do,do',0,'review','fhd60',False),
    'pages':('db',0,'pages','fhd60',False),
    'language':('uo',0,'zh-hans','scope',True),
    'stills':('b',0,'stills','fhd60',False),
    'high-speed':('b',0,'highspeed','fhd60',False),
}


TESTS.update({
    'speedcheck':('uo',0,'speedcheck','dci50',False),
    'speed-on':('uo',0,'speedon','fast',False),
    'speed-cancel':('uo',0,'speedback','scope',True),
})

# The original three columns remain available after a cinema selection.
TESTS.update({
    'pal25':('uo,ddo',1,'pal25','uhd25',False),
    'pal50':('uo,do',1,'pal50','fhd50',False),
    'hd':('uo',0,'hd','hd24',False),
    'dci200':('uo',0,'dci200','dci200',False),
})
