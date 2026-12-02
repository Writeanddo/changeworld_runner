"""Pigments multiply the original scan in linear RGB. All courses share metre-scale UVs."""
# RGB multiplier, 2K scan, metallic, clear coat, emission
finishes = {
    "InductionSteel": ((.51,.64,.72), "Metal032", .86, .19, 0),
    "BrushedNickel": ((.96,.99,1.0), "Metal032", .91, .16, 0),
    "MagnetGlass": ((.10,.81,.95), "metal_plate", .38, .72, 2.8),
    "RunnerGrip": ((.43,.49,.54), "metal_plate", .55, .12, 0),
    "VermilionElm": ((1.38,.32,.19), "wood_planks_dirt", .02, .46, 0),
    "HoneyElm": ((1.35,.91,.61), "wood_planks_dirt", .01, .26, 0),
    "GiltBronze": ((1.0,.58,.24), "Metal032", .77, .24, .12),
    "WindInlay": ((1.0,.61,.18), "Metal032", .45, .38, 1.4),
    "BridgeAshlar": ((.97,1.03,.94), "sandstone_cracks", .02, .13, 0),
}
