#!/usr/bin/env bash
# Genre grade presets — ffmpeg video filter chains applied to the whole episode AFTER concat,
# so every generation gets the same finishing grade (it also hides small grade drift between
# generations). Sourced by assemble.sh: GRADE=horror picks GRADES[horror]. Each chain is
# tested on ffmpeg 7.1. Keep them gentle: H3 already renders the light you asked for in the
# prompt — the grade unifies and pushes, it does not invent the look.
#
# Add a preset: one line, plain filter chain, no labels, commas between filters.
declare -gA GRADES=(
  [none]="null"
  # vlog / maker / lo-fi: warm, a touch of saturation
  [warm]="eq=saturation=1.08:contrast=1.03,colorbalance=rs=.04:bs=-.04"
  # comedy / sitcom / kids-adjacent: bright, clean, nothing moody
  [bright]="eq=brightness=0.02:saturation=1.06:contrast=1.02"
  # horror: desaturated, cold shadows, crushed blacks, vignette, moving grain
  [horror]="eq=saturation=0.72:contrast=1.12:brightness=-0.03,colorbalance=bs=.06:gs=.02:rh=-.03,vignette=PI/4,noise=alls=8:allf=t"
  # found footage / VHS horror: soft, chroma bleed, grain
  [vhs]="scale=iw/2:ih/2,scale=iw*2:ih*2:flags=bilinear,rgbashift=rh=3:bh=-3,eq=saturation=0.85:contrast=1.08,noise=alls=14:allf=t"
  # thriller / sci-fi action: teal shadows, warm skin
  [tealorange]="colorbalance=rs=-.06:bs=.08:rh=.06:bh=-.06,eq=contrast=1.08:saturation=0.92"
  # action: teal-orange pushed harder plus edge crispness
  [action]="colorbalance=rs=-.07:bs=.09:rh=.08:bh=-.07,eq=contrast=1.15:saturation=1.05,unsharp=5:5:0.5"
  # drama: muted, slightly warm highlights, fine grain
  [drama]="eq=saturation=0.86:contrast=1.04,colorbalance=rh=.03:bh=-.02,noise=alls=4:allf=t"
  # romance: lifted blacks, warm highlights, soft
  [romance]="curves=all='0/0.06 0.5/0.53 1/0.97',colorbalance=rh=.05:gh=.02:bs=-.02,eq=saturation=1.04,gblur=sigma=0.6"
  # noir: black and white, hard contrast, vignette, grain
  [noir]="hue=s=0,eq=contrast=1.35:brightness=-0.04,vignette=PI/3.5,noise=alls=10:allf=t"
  # sci-fi: cool, clean, slightly cyan mids
  [scifi]="colorbalance=bs=.08:bm=.04:gm=.02:rh=-.03,eq=contrast=1.1:saturation=0.9"
  # fantasy / fairy tale: rich, warm, lifted
  [fantasy]="eq=saturation=1.18:contrast=1.04,colorbalance=rh=.05:gm=.03,curves=all='0/0.03 1/1'"
  # documentary / nature: near-neutral, just a touch of contrast
  [doc]="eq=contrast=1.04:saturation=0.97"
  # western: bleached, dusty warm, hard contrast
  [western]="colorbalance=rs=.08:gs=.03:bs=-.1,eq=saturation=0.78:contrast=1.12,curves=preset=vintage"
  # anime: H3 already renders cel colour — only a small pop
  [anime]="eq=saturation=1.12:contrast=1.05"
  # commercial / product: clean, crisp, slightly bright
  [commercial]="eq=contrast=1.05:saturation=1.06:brightness=0.01,unsharp=5:5:0.4"
  # kids / cartoon: saturated and bright
  [kids]="eq=saturation=1.25:brightness=0.02:contrast=1.03"
  # music video: punchy contrast, deep blacks
  [mv]="eq=contrast=1.2:saturation=1.12:brightness=-0.02,vignette=PI/5"
)
