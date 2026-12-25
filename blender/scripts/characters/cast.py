"""家里五口人的样子（年龄、身形、脸型）。脸都是调出来的，不照着谁的照片。"""
from characters.human import Human

E = 'eyes/|-eye-'
PEOPLE = {
    'father': dict(age=76, male=1, height=1.72, muscle=.52, weight=.66, feats={
        'head/head-square': .45, 'head/head-fat-incr': .35, 'head/head-scale-horiz-incr': .25, 'chin/chin-width-incr': .35, 'cheek/|-cheek-volume-incr': .25, 'neck/neck-double-incr': .35,
        E + 'height2-decr': .35, E + 'eyefold-down': .35, E + 'bag-incr': .6, 'head/head-age-incr': .35, 'forehead/foretemple-decr': .15, E + 'epicanthus-in': .4, 'mouth/mouth-laugh-lines-in': .75, 'nose/nose-width3-incr': .3, 'nose/nose-volume-incr': .2,
        'eyebrows/eyebrows-trans-down': .2, 'stomach/stomach-tone-decr': .35, 'expression/units/asian/mouth-corner-puller': .45, 'ears/|-ear-lobe-incr': .4}),
    'mother': dict(age=26, male=0, height=1.58, muscle=.42, weight=.42, feats={                    # 三十出头，年轻秀气
        'armslegs/|-upperarm-fat-decr': .5, 'armslegs/|-upperleg-fat-decr': .45, 'armslegs/|-lowerleg-fat-decr': .4, 'armslegs/|-upperarm-shoulder-muscle-decr': .5,
        'head/head-oval': .55, 'head/head-fat-decr': .10, 'cheek/|-cheek-volume-incr': .12, 'chin/chin-width-decr': .25, E + 'scale-incr': .22, E + 'height2-incr': .12, E + 'bag-decr': .4, E + 'epicanthus-in': .3,
        'nose/nose-width3-decr': .15, 'nose/nose-scale-horiz-decr': .12, 'mouth/mouth-lowerlip-volume-incr': .15, 'expression/units/asian/mouth-corner-puller': .32, 'expression/units/asian/eye-left-closure': .26, 'expression/units/asian/eye-right-closure': .26}),
    'girl': dict(age=10, male=0, height=1.38, muscle=.45, weight=.45, feats={'head/head-round': .25, E + 'epicanthus-in': .3, 'expression/units/asian/mouth-corner-puller': .25}),
    'boy6': dict(age=6.5, male=1, height=1.16, muscle=.45, weight=.5, feats={'head/head-round': .3, E + 'epicanthus-in': .3, 'cheek/|-cheek-volume-incr': .25, 'expression/units/asian/mouth-corner-puller': .75}),
    'boy8': dict(age=8.5, male=1, height=1.28, muscle=.45, weight=.44, feats={'head/head-oval': .3, E + 'epicanthus-in': .3, 'ears/|-ear-wing-incr': .3, 'expression/units/asian/mouth-corner-puller': .55}),
}


def person(name):
    return Human(**PEOPLE[name])
