# GENERATED from presets.json by game-vfx/scripts/build_presets.py - edit presets.json, then rebuild.
# (or add presets at runtime: VFX.register_preset("name", {...}))
extends RefCounted

const DATA := {
 "_doc": "Shared particle presets for game-vfx (Godot vfx.gd and three.js vfx.js read this same file). Units: meters, seconds, degrees. Each preset = layers (one emitter each) + optional light flash/shake. colors = [[t, '#rrggbbaa'], ...] over the particle life. size = [start, end] quad size in m. speed/lifetime = [min, max]. spread = cone half-angle around dir (180 = all directions). drag = linear damping in m/s^2 (Godot damping semantics). radial = extra speed away from (+) or toward (-) the emitter centre. stretch > 0 = velocity-aligned streak (quad height = size*(1+stretch)). billboard: 'camera' | 'flat' (lies on the XZ plane) | 'stretch'. energy > 1 = HDR brightness for bloom/glow. turbulence = random wandering that REDIRECTS velocity (Godot semantics): only for slow ambient motes/sparks, never for things that must keep falling/rising (snow, rain, smoke columns). loop presets emit `rate` particles/s until stopped (preprocess = seconds simulated at spawn so ambient loops start full); one-shot presets emit `count` at once after `delay`.",
 "hit_spark": {
  "duration": 0.6,
  "shake": 0.15,
  "layers": [
   {
    "tex": "spark",
    "blend": "add",
    "count": 18,
    "lifetime": [
     0.18,
     0.35
    ],
    "shape": {
     "type": "point"
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 180,
    "speed": [
     5,
     10
    ],
    "gravity": [
     0,
     -9,
     0
    ],
    "drag": 8,
    "size": [
     0.12,
     0.04
    ],
    "stretch": 2.5,
    "billboard": "stretch",
    "energy": 3,
    "colors": [
     [
      0,
      "#fff6d8ff"
     ],
     [
      0.4,
      "#ffc04aff"
     ],
     [
      1,
      "#ff5a1000"
     ]
    ]
   },
   {
    "tex": "flare",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.12,
     0.12
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.9,
     0.3
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#ffd08000"
     ]
    ]
   }
  ]
 },
 "hit_flash": {
  "duration": 0.5,
  "layers": [
   {
    "tex": "star",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.22,
     0.22
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.6,
     1.5
    ],
    "spin": [
     90,
     90
    ],
    "energy": 2.5,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      0.5,
      "#bfe8ffff"
     ],
     [
      1,
      "#66ccff00"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.3,
     0.3
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.3,
     1.8
    ],
    "energy": 2,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#66ccff00"
     ]
    ]
   },
   {
    "tex": "soft",
    "blend": "add",
    "count": 10,
    "lifetime": [
     0.2,
     0.4
    ],
    "shape": {
     "type": "point"
    },
    "spread": 180,
    "speed": [
     2,
     4
    ],
    "drag": 6,
    "size": [
     0.18,
     0.02
    ],
    "energy": 2,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#66ccff00"
     ]
    ]
   }
  ]
 },
 "dust_puff": {
  "duration": 1.0,
  "layers": [
   {
    "tex": "smoke",
    "blend": "alpha",
    "count": 10,
    "lifetime": [
     0.5,
     0.9
    ],
    "shape": {
     "type": "ring",
     "radius": 0.15
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 80,
    "speed": [
     0.6,
     1.4
    ],
    "gravity": [
     0,
     0.3,
     0
    ],
    "drag": 2.2,
    "size": [
     0.25,
     0.7
    ],
    "spin": [
     -60,
     60
    ],
    "colors": [
     [
      0,
      "#c9b79aa0"
     ],
     [
      0.5,
      "#b8a88c70"
     ],
     [
      1,
      "#a8987c00"
     ]
    ]
   }
  ]
 },
 "explosion": {
  "duration": 2.6,
  "shake": 0.7,
  "light": {
   "color": "#ff9a40",
   "energy": 30,
   "range": 10,
   "time": 0.4
  },
  "layers": [
   {
    "tex": "flare",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.15,
     0.15
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     3.5,
     5
    ],
    "energy": 4,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#ffcc6600"
     ]
    ]
   },
   {
    "tex": "smoke",
    "blend": "add",
    "count": 22,
    "lifetime": [
     0.5,
     0.9
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.4
    },
    "spread": 180,
    "speed": [
     1.5,
     4
    ],
    "drag": 5,
    "gravity": [
     0,
     2,
     0
    ],
    "size": [
     1.0,
     2.2
    ],
    "spin": [
     -90,
     90
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#fff2b0ff"
     ],
     [
      0.25,
      "#ffa030ff"
     ],
     [
      0.6,
      "#d0401cc0"
     ],
     [
      1,
      "#30101000"
     ]
    ]
   },
   {
    "tex": "smoke",
    "blend": "alpha",
    "count": 22,
    "delay": 0.12,
    "lifetime": [
     1.4,
     2.2
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.6
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 70,
    "speed": [
     0.8,
     2.2
    ],
    "drag": 1.2,
    "gravity": [
     0,
     1.2,
     0
    ],
    "size": [
     1.4,
     3.4
    ],
    "spin": [
     -40,
     40
    ],
    "colors": [
     [
      0,
      "#2c2724f0"
     ],
     [
      0.5,
      "#3c3834c0"
     ],
     [
      1,
      "#4a464200"
     ]
    ]
   },
   {
    "tex": "spark",
    "blend": "add",
    "count": 30,
    "lifetime": [
     0.5,
     1.1
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.3
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 100,
    "speed": [
     6,
     13
    ],
    "gravity": [
     0,
     -12,
     0
    ],
    "drag": 1.5,
    "size": [
     0.18,
     0.08
    ],
    "stretch": 2,
    "billboard": "stretch",
    "energy": 3,
    "colors": [
     [
      0,
      "#fff0c0ff"
     ],
     [
      0.5,
      "#ff9020ff"
     ],
     [
      1,
      "#ff300000"
     ]
    ]
   },
   {
    "tex": "soft",
    "blend": "alpha",
    "count": 12,
    "lifetime": [
     0.9,
     1.4
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.3
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 75,
    "speed": [
     4,
     8
    ],
    "gravity": [
     0,
     -14,
     0
    ],
    "size": [
     0.22,
     0.18
    ],
    "spin": [
     -300,
     300
    ],
    "colors": [
     [
      0,
      "#2a2522ff"
     ],
     [
      0.8,
      "#2a2522ff"
     ],
     [
      1,
      "#2a252200"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.45,
     0.45
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.5,
     8
    ],
    "billboard": "flat",
    "energy": 2.5,
    "colors": [
     [
      0,
      "#ffe0a0ff"
     ],
     [
      1,
      "#ff804000"
     ]
    ]
   }
  ]
 },
 "fire": {
  "loop": true,
  "preprocess": 1.0,
  "light": {
   "color": "#ff8a30",
   "energy": 6,
   "range": 6,
   "time": 0,
   "flicker": 0.25
  },
  "layers": [
   {
    "tex": "smoke",
    "blend": "add",
    "rate": 42,
    "lifetime": [
     0.5,
     0.85
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.25
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 12,
    "speed": [
     1.2,
     2.2
    ],
    "gravity": [
     0,
     1.5,
     0
    ],
    "drag": 0.5,
    "size": [
     0.75,
     0.15
    ],
    "spin": [
     -90,
     90
    ],
    "energy": 1.7,
    "colors": [
     [
      0,
      "#ffa030ff"
     ],
     [
      0.35,
      "#ff5a14e0"
     ],
     [
      0.7,
      "#b01c08a0"
     ],
     [
      1,
      "#30080000"
     ]
    ]
   },
   {
    "tex": "flare",
    "blend": "add",
    "rate": 6,
    "lifetime": [
     0.3,
     0.5
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.12
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 10,
    "speed": [
     0.3,
     0.6
    ],
    "size": [
     0.7,
     0.4
    ],
    "energy": 1.2,
    "colors": [
     [
      0,
      "#ffd08060"
     ],
     [
      1,
      "#ff802000"
     ]
    ]
   },
   {
    "tex": "smoke",
    "blend": "alpha",
    "rate": 6,
    "lifetime": [
     1.2,
     1.8
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.15
    },
    "offset": [
     0,
     0.9,
     0
    ],
    "dir": [
     0,
     1,
     0
    ],
    "spread": 10,
    "speed": [
     0.6,
     1.0
    ],
    "size": [
     0.4,
     1.4
    ],
    "spin": [
     -30,
     30
    ],
    "colors": [
     [
      0,
      "#30282400"
     ],
     [
      0.25,
      "#30282470"
     ],
     [
      1,
      "#4a444000"
     ]
    ]
   },
   {
    "tex": "spark",
    "blend": "add",
    "rate": 8,
    "lifetime": [
     0.6,
     1.2
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.2
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 25,
    "speed": [
     1.5,
     3.0
    ],
    "gravity": [
     0,
     0.5,
     0
    ],
    "turbulence": 1.5,
    "size": [
     0.05,
     0.02
    ],
    "stretch": 1.5,
    "billboard": "stretch",
    "energy": 3,
    "colors": [
     [
      0,
      "#ffe0a0ff"
     ],
     [
      1,
      "#ff602000"
     ]
    ]
   }
  ]
 },
 "torch": {
  "loop": true,
  "preprocess": 1.0,
  "light": {
   "color": "#ff9a40",
   "energy": 3,
   "range": 4,
   "time": 0,
   "flicker": 0.3
  },
  "layers": [
   {
    "tex": "smoke",
    "blend": "add",
    "rate": 28,
    "lifetime": [
     0.35,
     0.6
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.06
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 10,
    "speed": [
     0.7,
     1.2
    ],
    "gravity": [
     0,
     1,
     0
    ],
    "size": [
     0.32,
     0.06
    ],
    "spin": [
     -90,
     90
    ],
    "energy": 1.5,
    "colors": [
     [
      0,
      "#ffc050e0"
     ],
     [
      0.4,
      "#ff7a18c0"
     ],
     [
      1,
      "#a0180800"
     ]
    ]
   },
   {
    "tex": "smoke",
    "blend": "alpha",
    "rate": 6,
    "delay": 0.0,
    "lifetime": [
     1.0,
     1.6
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.05
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 8,
    "speed": [
     0.6,
     0.9
    ],
    "drag": 0.1,
    "size": [
     0.15,
     0.55
    ],
    "spin": [
     -30,
     30
    ],
    "offset": [
     0,
     0.35,
     0
    ],
    "colors": [
     [
      0,
      "#30303000"
     ],
     [
      0.2,
      "#3a383660"
     ],
     [
      1,
      "#4a484400"
     ]
    ]
   }
  ]
 },
 "smoke_column": {
  "loop": true,
  "preprocess": 3,
  "layers": [
   {
    "tex": "smoke",
    "blend": "alpha",
    "rate": 18,
    "lifetime": [
     2.5,
     3.5
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.3
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 8,
    "speed": [
     1.0,
     1.6
    ],
    "drag": 0.15,
    "gravity": [
     0.35,
     0.1,
     0
    ],
    "size": [
     0.8,
     3.0
    ],
    "spin": [
     -25,
     25
    ],
    "colors": [
     [
      0,
      "#3a363200"
     ],
     [
      0.1,
      "#3a3632d0"
     ],
     [
      0.6,
      "#5a565290"
     ],
     [
      1,
      "#6a666200"
     ]
    ]
   }
  ]
 },
 "magic_charge": {
  "loop": true,
  "light": {
   "color": "#a070ff",
   "energy": 4,
   "range": 4,
   "time": 0
  },
  "layers": [
   {
    "tex": "soft",
    "blend": "add",
    "rate": 60,
    "lifetime": [
     0.45,
     0.6
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.9,
     "surface": true
    },
    "speed": [
     0,
     0
    ],
    "radial": [
     -2.2,
     -1.6
    ],
    "size": [
     0.05,
     0.14
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#b58cff00"
     ],
     [
      0.3,
      "#c9a6ffff"
     ],
     [
      1,
      "#ffffffff"
     ]
    ]
   },
   {
    "tex": "flare",
    "blend": "add",
    "rate": 12,
    "lifetime": [
     0.25,
     0.35
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.5,
     0.8
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#e0d0ffff"
     ],
     [
      1,
      "#8050ff00"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "rate": 3,
    "lifetime": [
     0.5,
     0.5
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     1.6,
     0.2
    ],
    "energy": 2,
    "colors": [
     [
      0,
      "#a070ff00"
     ],
     [
      0.5,
      "#a070ffff"
     ],
     [
      1,
      "#ffffff00"
     ]
    ]
   }
  ]
 },
 "magic_trail": {
  "loop": true,
  "layers": [
   {
    "tex": "soft",
    "blend": "add",
    "rate": 70,
    "lifetime": [
     0.3,
     0.55
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.06
    },
    "spread": 180,
    "speed": [
     0.05,
     0.3
    ],
    "size": [
     0.28,
     0.02
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      0.3,
      "#b58cffff"
     ],
     [
      1,
      "#5020c000"
     ]
    ]
   },
   {
    "tex": "star",
    "blend": "add",
    "rate": 14,
    "lifetime": [
     0.4,
     0.7
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.12
    },
    "spread": 180,
    "speed": [
     0.2,
     0.6
    ],
    "gravity": [
     0,
     -1,
     0
    ],
    "size": [
     0.16,
     0.0
    ],
    "spin": [
     -180,
     180
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#c9a6ff00"
     ]
    ]
   }
  ]
 },
 "magic_impact": {
  "duration": 0.9,
  "shake": 0.25,
  "light": {
   "color": "#a070ff",
   "energy": 12,
   "range": 6,
   "time": 0.3
  },
  "layers": [
   {
    "tex": "flare",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.2,
     0.2
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     2.0,
     0.5
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#a070ff00"
     ]
    ]
   },
   {
    "tex": "soft",
    "blend": "add",
    "count": 28,
    "lifetime": [
     0.3,
     0.6
    ],
    "shape": {
     "type": "point"
    },
    "spread": 180,
    "speed": [
     3,
     6
    ],
    "drag": 7,
    "size": [
     0.2,
     0.0
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      0.4,
      "#c9a6ffff"
     ],
     [
      1,
      "#6030ff00"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.35,
     0.35
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.3,
     2.6
    ],
    "energy": 2.5,
    "colors": [
     [
      0,
      "#e0d0ffff"
     ],
     [
      1,
      "#8050ff00"
     ]
    ]
   }
  ]
 },
 "heal_aura": {
  "loop": true,
  "layers": [
   {
    "tex": "soft",
    "blend": "add",
    "rate": 30,
    "lifetime": [
     0.9,
     1.4
    ],
    "shape": {
     "type": "ring",
     "radius": 0.6
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 5,
    "speed": [
     0.8,
     1.5
    ],
    "size": [
     0.2,
     0.06
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#8cff9c00"
     ],
     [
      0.2,
      "#8cff9cff"
     ],
     [
      1,
      "#30ff6000"
     ]
    ]
   },
   {
    "tex": "star",
    "blend": "add",
    "rate": 6,
    "lifetime": [
     0.8,
     1.2
    ],
    "shape": {
     "type": "ring",
     "radius": 0.45
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 10,
    "speed": [
     0.6,
     1.0
    ],
    "size": [
     0.32,
     0.08
    ],
    "spin": [
     -90,
     90
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#d0ffd8ff"
     ],
     [
      1,
      "#40ff7000"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "rate": 1.6,
    "lifetime": [
     0.9,
     0.9
    ],
    "shape": {
     "type": "point"
    },
    "offset": [
     0,
     0.05,
     0
    ],
    "speed": [
     0,
     0
    ],
    "size": [
     0.4,
     1.6
    ],
    "billboard": "flat",
    "energy": 2,
    "colors": [
     [
      0,
      "#8cff9cff"
     ],
     [
      1,
      "#30ff6000"
     ]
    ]
   }
  ]
 },
 "buff_aura": {
  "loop": true,
  "layers": [
   {
    "tex": "spark",
    "blend": "add",
    "rate": 36,
    "lifetime": [
     0.5,
     0.9
    ],
    "shape": {
     "type": "ring",
     "radius": 0.55
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 3,
    "speed": [
     1.8,
     2.8
    ],
    "size": [
     0.1,
     0.04
    ],
    "stretch": 2,
    "billboard": "stretch",
    "energy": 3,
    "colors": [
     [
      0,
      "#ffd06000"
     ],
     [
      0.2,
      "#ffd060ff"
     ],
     [
      1,
      "#ff802000"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "rate": 2.5,
    "lifetime": [
     0.6,
     0.6
    ],
    "shape": {
     "type": "point"
    },
    "offset": [
     0,
     0.05,
     0
    ],
    "speed": [
     0,
     0
    ],
    "size": [
     1.6,
     0.6
    ],
    "billboard": "flat",
    "energy": 2,
    "colors": [
     [
      0,
      "#ffd06000"
     ],
     [
      0.4,
      "#ffd060ff"
     ],
     [
      1,
      "#ff802000"
     ]
    ]
   }
  ]
 },
 "pickup_sparkle": {
  "loop": true,
  "layers": [
   {
    "tex": "star",
    "blend": "add",
    "rate": 7,
    "lifetime": [
     0.5,
     0.9
    ],
    "shape": {
     "type": "sphere",
     "radius": 0.4
    },
    "speed": [
     0,
     0.1
    ],
    "size": [
     0.0,
     0.35
    ],
    "spin": [
     -120,
     120
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#fff5c0ff"
     ],
     [
      0.5,
      "#ffe070ff"
     ],
     [
      1,
      "#ffc04000"
     ]
    ]
   },
   {
    "tex": "soft",
    "blend": "add",
    "rate": 14,
    "lifetime": [
     0.8,
     1.2
    ],
    "shape": {
     "type": "ring",
     "radius": 0.3
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 10,
    "speed": [
     0.2,
     0.5
    ],
    "size": [
     0.09,
     0.03
    ],
    "energy": 2,
    "colors": [
     [
      0,
      "#fff5c000"
     ],
     [
      0.3,
      "#ffe070ff"
     ],
     [
      1,
      "#ffc04000"
     ]
    ]
   }
  ]
 },
 "collect_burst": {
  "duration": 0.9,
  "layers": [
   {
    "tex": "star",
    "blend": "add",
    "count": 14,
    "lifetime": [
     0.35,
     0.7
    ],
    "shape": {
     "type": "point"
    },
    "spread": 180,
    "speed": [
     2.5,
     4.5
    ],
    "drag": 6,
    "gravity": [
     0,
     -2,
     0
    ],
    "size": [
     0.3,
     0.0
    ],
    "spin": [
     -360,
     360
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      0.4,
      "#ffe070ff"
     ],
     [
      1,
      "#ffa02000"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.3,
     0.3
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.2,
     1.5
    ],
    "energy": 2,
    "colors": [
     [
      0,
      "#fff0a0ff"
     ],
     [
      1,
      "#ffc04000"
     ]
    ]
   },
   {
    "tex": "flare",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.15,
     0.15
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     1.0,
     0.2
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#ffe07000"
     ]
    ]
   }
  ]
 },
 "level_up": {
  "duration": 2.2,
  "light": {
   "color": "#ffd860",
   "energy": 10,
   "range": 6,
   "time": 1.2
  },
  "layers": [
   {
    "tex": "spark",
    "blend": "add",
    "count": 60,
    "lifetime": [
     0.7,
     1.4
    ],
    "shape": {
     "type": "ring",
     "radius": 0.6
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 2,
    "speed": [
     3,
     6
    ],
    "drag": 1,
    "size": [
     0.12,
     0.05
    ],
    "stretch": 3,
    "billboard": "stretch",
    "energy": 3,
    "colors": [
     [
      0,
      "#fffbe0ff"
     ],
     [
      0.5,
      "#ffd860ff"
     ],
     [
      1,
      "#ffa03000"
     ]
    ]
   },
   {
    "tex": "soft",
    "blend": "add",
    "count": 40,
    "lifetime": [
     1.0,
     1.8
    ],
    "shape": {
     "type": "ring",
     "radius": 0.45
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 4,
    "speed": [
     1.5,
     3.5
    ],
    "turbulence": 0.6,
    "size": [
     0.12,
     0.02
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#ffd86000"
     ]
    ]
   },
   {
    "tex": "ring",
    "blend": "add",
    "count": 2,
    "lifetime": [
     0.6,
     0.9
    ],
    "shape": {
     "type": "point"
    },
    "offset": [
     0,
     0.05,
     0
    ],
    "speed": [
     0,
     0
    ],
    "size": [
     0.4,
     3.2
    ],
    "billboard": "flat",
    "energy": 2.5,
    "colors": [
     [
      0,
      "#fff0a0ff"
     ],
     [
      1,
      "#ffc04000"
     ]
    ]
   },
   {
    "tex": "star",
    "blend": "add",
    "count": 1,
    "delay": 0.5,
    "lifetime": [
     0.6,
     0.6
    ],
    "shape": {
     "type": "point"
    },
    "offset": [
     0,
     2.4,
     0
    ],
    "speed": [
     0,
     0
    ],
    "size": [
     0.5,
     2.0
    ],
    "spin": [
     60,
     60
    ],
    "energy": 3,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#ffd86000"
     ]
    ]
   }
  ]
 },
 "rain": {
  "loop": true,
  "preprocess": 0.7,
  "follow_camera": true,
  "layers": [
   {
    "tex": "drop",
    "blend": "add",
    "rate": 900,
    "lifetime": [
     0.7,
     0.7
    ],
    "shape": {
     "type": "box",
     "size": [
      24,
      0.5,
      24
     ]
    },
    "offset": [
     0,
     9,
     0
    ],
    "dir": [
     0.08,
     -1,
     0
    ],
    "spread": 1,
    "speed": [
     16,
     18
    ],
    "size": [
     0.06,
     0.06
    ],
    "stretch": 6,
    "billboard": "stretch",
    "energy": 1.0,
    "colors": [
     [
      0,
      "#c0d0ffd0"
     ],
     [
      1,
      "#c0d0ffd0"
     ]
    ]
   }
  ]
 },
 "snow": {
  "loop": true,
  "preprocess": 8,
  "follow_camera": true,
  "layers": [
   {
    "tex": "flake",
    "blend": "alpha",
    "rate": 320,
    "lifetime": [
     7,
     9
    ],
    "shape": {
     "type": "box",
     "size": [
      24,
      0.5,
      24
     ]
    },
    "offset": [
     0,
     8,
     0
    ],
    "dir": [
     0,
     -1,
     0
    ],
    "spread": 10,
    "speed": [
     0.8,
     1.3
    ],
    "gravity": [
     0.15,
     -0.2,
     0
    ],
    "size": [
     0.13,
     0.13
    ],
    "spin": [
     -60,
     60
    ],
    "colors": [
     [
      0,
      "#ffffff00"
     ],
     [
      0.05,
      "#ffffffff"
     ],
     [
      0.9,
      "#ffffffff"
     ],
     [
      1,
      "#ffffff00"
     ]
    ]
   }
  ]
 },
 "fireflies": {
  "loop": true,
  "preprocess": 5,
  "layers": [
   {
    "tex": "soft",
    "blend": "add",
    "rate": 6,
    "lifetime": [
     4,
     6
    ],
    "shape": {
     "type": "box",
     "size": [
      6,
      1.5,
      6
     ]
    },
    "offset": [
     0,
     1.0,
     0
    ],
    "speed": [
     0.05,
     0.2
    ],
    "spread": 180,
    "turbulence": 0.8,
    "size": [
     0.12,
     0.12
    ],
    "energy": 4,
    "colors": [
     [
      0,
      "#d8ff6000"
     ],
     [
      0.2,
      "#d8ff60ff"
     ],
     [
      0.5,
      "#d8ff6040"
     ],
     [
      0.75,
      "#d8ff60ff"
     ],
     [
      1,
      "#d8ff6000"
     ]
    ]
   }
  ]
 },
 "waterfall_splash": {
  "loop": true,
  "preprocess": 1.5,
  "layers": [
   {
    "tex": "smoke",
    "blend": "alpha",
    "rate": 16,
    "lifetime": [
     1.0,
     1.6
    ],
    "shape": {
     "type": "box",
     "size": [
      1.6,
      0.1,
      0.4
     ]
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 50,
    "speed": [
     0.6,
     1.4
    ],
    "drag": 0.6,
    "size": [
     0.6,
     1.8
    ],
    "spin": [
     -30,
     30
    ],
    "colors": [
     [
      0,
      "#ffffffa0"
     ],
     [
      1,
      "#e8f4ff00"
     ]
    ]
   },
   {
    "tex": "soft",
    "blend": "add",
    "rate": 60,
    "lifetime": [
     0.4,
     0.8
    ],
    "shape": {
     "type": "box",
     "size": [
      1.6,
      0.1,
      0.4
     ]
    },
    "dir": [
     0,
     1,
     0
    ],
    "spread": 35,
    "speed": [
     2,
     4
    ],
    "gravity": [
     0,
     -9.8,
     0
    ],
    "size": [
     0.07,
     0.04
    ],
    "energy": 1.4,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#d0e8ff00"
     ]
    ]
   }
  ]
 },
 "muzzle_flash": {
  "duration": 0.25,
  "light": {
   "color": "#ffc070",
   "energy": 8,
   "range": 4,
   "time": 0.08
  },
  "layers": [
   {
    "tex": "star",
    "blend": "add",
    "count": 1,
    "lifetime": [
     0.06,
     0.06
    ],
    "shape": {
     "type": "point"
    },
    "speed": [
     0,
     0
    ],
    "size": [
     0.6,
     0.8
    ],
    "spin": [
     0,
     0
    ],
    "energy": 4,
    "colors": [
     [
      0,
      "#ffffffff"
     ],
     [
      1,
      "#ffb04000"
     ]
    ]
   },
   {
    "tex": "spark",
    "blend": "add",
    "count": 6,
    "lifetime": [
     0.08,
     0.15
    ],
    "shape": {
     "type": "point"
    },
    "dir": [
     0,
     0,
     -1
    ],
    "spread": 15,
    "speed": [
     6,
     10
    ],
    "size": [
     0.08,
     0.03
    ],
    "stretch": 2,
    "billboard": "stretch",
    "energy": 3,
    "colors": [
     [
      0,
      "#fff0c0ff"
     ],
     [
      1,
      "#ff802000"
     ]
    ]
   }
  ]
 }
}
