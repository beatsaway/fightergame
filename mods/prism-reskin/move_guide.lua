-- Original LF2 v2.0a special-move reference, normalized for the in-game Move Guide.
-- Names, costs and commands come from the official LF2 v2.0a readme special-move list.
-- Display commands are action names: GUARD, ATTACK, JUMP and FWD/UP/DOWN directions.
return {
    order = {"deep", "john", "henry", "rudolf", "louis", "firen", "freeze", "dennis", "woody", "davis", "bandit", "hunter", "mark", "jack", "sorcerer", "monk", "jan", "knight", "justin", "bat", "louisex", "firzen", "julian"},
    fighters = {
        deep = {name = "Deep", hidden = false, moves = {
            {name = "Energy Blast", cost = "15 MP", input = "GUARD + FWD + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Strike", cost = "15 MP", input = "GUARD + DOWN + ATTACK"},
            {name = "Leap Attack", cost = "15 MP", input = "GUARD + UP + JUMP + ATTACK"},
            {name = "Leap Attack2", cost = "15 MP", input = "STRIKE + JUMP + ATTACK"},
            {name = "Dashing Strafe", cost = "30 MP", input = "GUARD + FWD + JUMP"},
        }},
        john = {name = "John", hidden = false, moves = {
            {name = "Energy Blast", cost = "15 MP", input = "GUARD + FWD + ATTACK"},
            {name = "Heal (others)", cost = "70 MP", input = "GUARD + UP + JUMP"},
            {name = "Energy Shield", cost = "20 MP", input = "GUARD + FWD + JUMP"},
            {name = "Energy Disk", cost = "50 MP", input = "GUARD + UP + ATTACK"},
            {name = "Heal (myself)", cost = "70 MP", input = "GUARD + DOWN + JUMP"},
        }},
        henry = {name = "Henry", hidden = false, moves = {
            {name = "Dragon Palm", cost = "30 MP", input = "GUARD + FWD + ATTACK"},
            {name = "Multiple Shot", cost = "30 MP", input = "GUARD + JUMP + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Critical Shot", cost = "40 MP", input = "GUARD + FWD + JUMP"},
            {name = "Sonata of the Death", cost = "70 MP", input = "GUARD + UP + JUMP"},
        }},
        rudolf = {name = "Rudolf", hidden = false, moves = {
            {name = "Leap Attack", cost = "0 MP", input = "GUARD + FWD + JUMP"},
            {name = "Multiple Ninja Star", cost = "20 MP", input = "GUARD + FWD + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Transform", cost = "30 MP", input = "GRAB + GUARD + JUMP + ATTACK"},
            {name = "Hide", cost = "70 MP", input = "GUARD + UP + JUMP"},
            {name = "Double", cost = "70 MP", input = "GUARD + DOWN + JUMP"},
        }},
        louis = {name = "Louis", hidden = false, moves = {
            {name = "Thunder Punch", cost = "10 MP", input = "RUN + ATTACK"},
            {name = "Thunder Punch", cost = "15 MP", input = "RUN + JUMP + ATTACK"},
            {name = "Thunder Kick", cost = "10 MP", input = "GUARD + FWD + JUMP"},
            {name = "Whirlwind Throw", cost = "15 MP", input = "GUARD + UP + JUMP"},
            {name = "Phoenix Palm", cost = "30 MP", input = "GUARD + FWD + ATTACK"},
        }},
        firen = {name = "Firen", hidden = false, moves = {
            {name = "Fire Ball", cost = "15 MP", input = "GUARD + FWD + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Blaze", cost = "15 MP + ...", input = "GUARD + FWD + JUMP"},
            {name = "Inferno", cost = "30 MP + ...", input = "GUARD + DOWN + JUMP"},
            {name = "Explosion", cost = "60 MP + 8 HP", input = "GUARD + UP + JUMP"},
        }},
        freeze = {name = "Freeze", hidden = false, moves = {
            {name = "Ice Blast", cost = "20 MP", input = "GUARD + FWD + ATTACK"},
            {name = "Summon Sword", cost = "30 MP", input = "GUARD + DOWN + JUMP"},
            {name = "Icicle", cost = "30 MP", input = "GUARD + FWD + JUMP"},
            {name = "Whirlwind", cost = "60 MP", input = "GUARD + UP + JUMP"},
        }},
        dennis = {name = "Dennis", hidden = false, moves = {
            {name = "Energy Blast", cost = "8 MP", input = "GUARD + FWD + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Shrafe", cost = "15 MP", input = "GUARD + DOWN + ATTACK"},
            {name = "Whirlwind Kick", cost = "15 MP + ...", input = "GUARD + FWD + JUMP"},
            {name = "Chasing Blast", cost = "20 MP", input = "GUARD + UP + ATTACK"},
        }},
        woody = {name = "Woody", hidden = false, moves = {
            {name = "Flip Kick", cost = "0 MP", input = "GUARD + UP + ATTACK"},
            {name = "Turning Kick", cost = "10 MP", input = "GUARD + DOWN + ATTACK"},
            {name = "Teleport", cost = "10 MP", input = "GUARD + UP + JUMP (to enemy) / GUARD + DOWN + JUMP (to friend)"},
            {name = "Energy Blast", cost = "25 MP", input = "GUARD + FWD + ATTACK"},
            {name = "Tiger Dash", cost = "40 MP", input = "GUARD + FWD + JUMP"},
        }},
        davis = {name = "Davis", hidden = false, moves = {
            {name = "Leap Attack", cost = "5 MP", input = "GUARD + UP + JUMP + ATTACK"},
            {name = "Energy Blast", cost = "8 MP", input = "GUARD + FWD + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Shrafe", cost = "15 MP", input = "GUARD + DOWN + ATTACK"},
            {name = "Dragon Punch", cost = "45 MP", input = "GUARD + UP + ATTACK"},
        }},
        bandit = {name = "Bandit", hidden = true, moves = {
        }},
        hunter = {name = "Hunter", hidden = true, moves = {
        }},
        mark = {name = "Mark", hidden = true, moves = {
            {name = "Crash Punch", cost = "0 MP", input = "GUARD + FWD + ATTACK (+ ATTACK)"},
            {name = "Body Attack", cost = "0 MP + ...", input = "GUARD + FWD + JUMP"},
        }},
        jack = {name = "Jack", hidden = true, moves = {
            {name = "Energy Blast", cost = "10 MP", input = "GUARD + FWD + ATTACK"},
            {name = "Flash Kick", cost = "25 MP", input = "GUARD + UP + ATTACK"},
        }},
        sorcerer = {name = "Sorcerer", hidden = true, moves = {
            {name = "Ice Blast", cost = "25 MP", input = "GUARD + FWD + JUMP"},
            {name = "Fire Ball", cost = "15 MP", input = "GUARD + FWD + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Heal (others)", cost = "70 MP", input = "GUARD + UP + JUMP"},
            {name = "Heal (myself)", cost = "70 MP", input = "GUARD + DOWN + JUMP"},
        }},
        monk = {name = "Monk", hidden = true, moves = {
            {name = "ShaoLin Palm", cost = "20 MP", input = "GUARD + FWD + ATTACK"},
        }},
        jan = {name = "Jan", hidden = true, moves = {
            {name = "Devil's Judgement", cost = "30 MP", input = "GUARD + UP + ATTACK"},
            {name = "Angel's Blessing", cost = "40 MP", input = "GUARD + UP + JUMP"},
        }},
        knight = {name = "Knight", hidden = true, moves = {
        }},
        justin = {name = "Justin", hidden = true, moves = {
            {name = "Wolf Punch", cost = "15 MP", input = "GUARD + DOWN + ATTACK (+ ATTACK...)"},
            {name = "Energy Blast", cost = "15 MP", input = "GUARD + FWD + ATTACK"},
        }},
        bat = {name = "Bat", hidden = true, moves = {
            {name = "Speed Punch", cost = "10 MP", input = "GUARD + FWD + JUMP"},
            {name = "Eye Laser", cost = "25 MP", input = "GUARD + FWD + ATTACK"},
            {name = "Summon Bats", cost = "40 MP", input = "GUARD + UP + JUMP"},
        }},
        louisex = {name = "LouisEX", hidden = true, moves = {
            {name = "Phoenix Dance", cost = "0 MP", input = "GUARD + DOWN + ATTACK"},
            {name = "Thunder Punch", cost = "6 MP", input = "RUN + ATTACK"},
            {name = "Thunder Punch", cost = "8 MP", input = "RUN + JUMP + ATTACK"},
            {name = "Phoenix Palm", cost = "20 MP", input = "GUARD + FWD + ATTACK (+ ATTACK + ATTACK...)"},
        }},
        firzen = {name = "Firzen", hidden = true, moves = {
            {name = "Firzen Cannon", cost = "5 MP + ...", input = "GUARD + FWD + JUMP"},
            {name = "Overwhelming Disaster", cost = "20 MP", input = "GUARD + UP + ATTACK (+ ATTACK + ATTACK...)"},
            {name = "Arctic Volcano", cost = "50 MP", input = "GUARD + UP + JUMP"},
        }},
        julian = {name = "Julian", hidden = true, moves = {
            {name = "Soul Punch", cost = "0 MP", input = "RUN + ATTACK"},
            {name = "Uppercut", cost = "0 MP", input = "GUARD + UP + ATTACK (+ ATTACK)"},
            {name = "Skull Blast", cost = "2 MP + ...", input = "GUARD + FWD + ATTACK (+ ATTACK...)"},
            {name = "Mirror Image", cost = "5 MP", input = "GUARD + JUMP + ATTACK (+ JUMP...)"},
            {name = "Big Bang", cost = "20 MP", input = "GUARD + UP + JUMP"},
            {name = "Soul Bomb", cost = "25 MP", input = "GUARD + FWD + JUMP"},
        }},
    },
}
