"""家里五口人的样子（年龄、身形、脸型）。脸都是调出来的，不照着谁的照片。"""
from characters.human import Human

E = 'eyes/|-eye-'
PEOPLE = {
    'father': dict(age=33, male=1, height=1.72, muscle=.60, weight=.52, feats={                    # 三十六七岁，结实、精神；宽脸、圆宽鼻头、单眼皮
        'head/head-square': .42, 'head/head-fat-incr': .16, 'head/head-scale-horiz-incr': .22, 'chin/chin-width-incr': .25, 'cheek/|-cheek-volume-incr': .22, 'cheek/|-cheek-bones-incr': .15,
        E + 'height2-decr': .28, E + 'eyefold-down': .30, E + 'bag-decr': .5, E + 'epicanthus-in': .5, 'nose/nose-width3-incr': .28, 'nose/nose-point-width-incr': .25, 'nose/nose-volume-incr': .10,
        'mouth/mouth-scale-horiz-incr': .12, 'mouth/mouth-lowerlip-volume-decr': .25, 'mouth/mouth-upperlip-volume-decr': .25, 'mouth/mouth-laugh-lines-in': .22, 'stomach/stomach-tone-incr': .6, 'torso/torso-vshape-incr': .25, 'expression/units/asian/mouth-corner-puller': .42}),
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
