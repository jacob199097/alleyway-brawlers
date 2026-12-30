# Underworld to 100: the last 31 cards, and their art prompts

**Painted on the home PC since (2026-12-30), not by ChatGPT:** the prompts below are only for doing one again. What holds is `docs/card_designs/underworld.json`.
Renamed, as their pictures became something else: "Rook, the Headless Courier" is now "Dash, the Headless Courier" (080, 081, 082).
Given another ability, so no two cards do the same: Obit, the Paper Boy (018).

**Done: ten are in the game (0.9.228)**: 071 to 073, 085, 087, 088, 090, 091, 094 and 100. Their pictures were painted on the home PC,
not by ChatGPT, so their prompts below are only for doing one again. 21 are still to make: 018, 074 to 084, 086, 089, 092, 093 and 095 to 099.

Underworld had 69 cards in the game (Veyr and the Skeleton token counted). These 31 take it to **100**: numbers 018, which
was free, and 071 to 100. With them the clan has 12 Strivers (36 cards), 28 Brawlers, 9 Heavies, 15 Hustles and 10 Ambushes.

All 31 have already been played in the rules without art, by CPUs: every effect works, and the numbers are tuned once. They may
still move a little when the finished cards are made (their rules, ready to use: `docs/card_designs/underworld.json`).

| Code | Card | Type | Auth | Rarity | ATK / DEF | Why it's needed |
|---|---|---|---|---|---|---|
| 018 | Obit, the Paper Boy | Brawler | 1 | 1 | 500 / 500 | a cheap card that helps you find another |
| 071 | Stitch, the Patchwork Boxer, LV1 | Striver | 1 | 1 | 500 / 800 | a Striver that wants to be hit |
| 072 | Stitch, the Patchwork Boxer, LV2 | Striver | 4 | 1 | 1600 / 1700 |  |
| 073 | Stitch, the Patchwork Boxer, LV3 | Striver | 7 | 1 | 2600 / 2600 |  |
| 074 | Granny Nightshade, LV1 | Striver | 1 | 2 | 200 / 600 | the clan's first POISON Striver |
| 075 | Granny Nightshade, LV2 | Striver | 4 | 2 | 1100 / 1600 |  |
| 076 | Granny Nightshade, LV3 | Striver | 7 | 2 | 2000 / 2700 |  |
| 077 | Mortello, the Vanishing Magician, LV1 | Striver | 2 | 3 | 700 / 900 | a Striver that rewards playing Hustles |
| 078 | Mortello, the Vanishing Magician, LV2 | Striver | 4 | 3 | 1500 / 1400 |  |
| 079 | Mortello, the Vanishing Magician, LV3 | Striver | 7 | 3 | 2400 / 2400 |  |
| 080 | Dash, the Headless Courier, LV1 | Striver | 2 | 4 | 900 / 200 | fast, and hits the player directly |
| 081 | Dash, the Headless Courier, LV2 | Striver | 5 | 4 | 2000 / 700 |  |
| 082 | Dash, the Headless Courier, LV3 | Striver | 8 | 4 | 3200 / 1600 |  |
| 083 | Rosa, the Last Call | Brawler | 3 | 2 | 900 / 1700 | keeps you alive while your Gutter fills |
| 084 | Skeleton Key Sal | Brawler | 3 | 2 | 1400 / 900 | the clan's first answer to face-down cards |
| 085 | Old Ivory, the Piano Man | Brawler | 2 | 2 | 900 / 800 | works from the Gutter: no Underworld card does that yet |
| 086 | Taxidermist Tilly | Brawler | 4 | 3 | 1800 / 1100 | turns every KO into a Skeleton |
| 087 | The Auditor | Brawler | 5 | 4 | 2000 / 1900 | empties the other player's Gutter and slows them down |
| 088 | Hush, the Night Librarian | Brawler | 3 | 3 | 1000 / 1900 | punishes whoever attacks it |
| 089 | Giggles, the Party Clown | Brawler | 2 | 2 | 900 / 900 | pays you for milling it |
| 090 | Gutterjaw, the Drain Beast | Heavy (1 sacrifice) | 7 | 3 | 2800 / 2200 | a big body that also fills your Gutter |
| 091 | The Reaper of Seventh Avenue | Heavy (2 sacrifices) | 10 | 5 | 3800 / 2600 | a Legendary finisher that clears a row |
| 092 | The Walking Cathedral | Heavy (3 sacrifices) | 9 | 4 | 3000 / 4500 | the clan's wall, and it brings the dead back |
| 093 | Dig Two Graves | Hustle | 1 | 2 | - | puts exactly what you want in your Gutter |
| 094 | Skeleton Crew | Hustle | 4 | 2 | - | three bodies at once |
| 095 | Blood Bank | Hustle | 1 | 1 | - | cheap Morale, better the fuller your Gutter |
| 096 | Cursed Ring | Hustle (Equip, on an enemy) | 2 | 3 | - | the clan's first way to weaken one enemy for good |
| 097 | Funeral Procession | Hustle (Continuous) | 2 | 3 | - | a card back each time you lose somebody |
| 098 | Dead Ringer | Ambush | 1 | 1 | - | a 1-cost Ambush that keeps somebody around |
| 099 | Sinkhole | Ambush | 4 | 3 | - | stops a whole row of attackers |
| 100 | Buried Alive | Ambush | 2 | 2 | - | costs the attacker its next turn too |

## Using the prompts (ChatGPT)

- **Everything but a LV2 or LV3:** attach one or two finished Underworld cards as the style reference (not the same one every
  time, and not Veyr), then paste the prompt.
- **A LV2 or LV3:** its prompt starts "The same character, now...". Attach the finished picture of the level before it. Doing all
  three levels in one chat, one after another, keeps the face the same.
- The card shows a wide window of a square picture: the top and bottom are cut off. Every prompt asks for what matters in the
  middle for that reason. If a head comes out near the top edge, ask: "same picture, camera further back".
- If ChatGPT refuses one, take out the scariest word and try again.
- Upload them to Card Forge 2 in any order: each picture is easy to match to its card.

---

## 018. Obit, the Paper Boy · Brawler

- When deployed: Draw 1 card, then discard 1 card.
- Flavour: "Extra, extra! You're in it. Page six."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A small ghostly newspaper boy of about ten in an oversized flat cap, a patched waistcoat and a scarf, his face pale and mischievous with glowing violet eyes and one missing tooth, standing on a wet street corner beside a shuttered newsstand and holding a folded newspaper up over his head as if shouting the headline. More newspapers flap out of his satchel and away down the street like birds. A lamp post and a parked old car behind him. Eye level, straight on. His face and the raised newspaper are in the middle of the picture. Colour scheme: deep violet and electric-purple light, blood-red neon from a diner across the road, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 071. Stitch, the Patchwork Boxer, LV1 · Striver

- When this card is attacked: PROMOTE this card.
- Flavour: "Go on, then. Hit me. Everyone else has."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A skinny young undead boxer sewn together from mismatched pieces, thick black stitches running across his cheek, neck and shoulders, one eye glowing violet and the other one a coat button, in baggy shorts, a vest and worn-out boxing gloves held together with tape. He sits on a wooden stool in the corner of a tiny basement boxing ring, leaning forward, gloves up, bruised but grinning. A single hanging lamp, old ropes, a brass bell on the post. Eye level, close three-quarter view. His face and both gloves are in the middle of the picture. Colour scheme: deep violet and electric-purple light, a blood-red ring corner and bell light, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 072. Stitch, the Patchwork Boxer, LV2 · Striver

- When this card is attacked: It gains +300 ATK and +300 DEF for this Brawl.
- When this card KOs a character: PROMOTE this card.
- Flavour: "They keep knocking bits off me. I keep better bits."

Attach the finished LV1.

```
The same character, now twice as wide and far heavier: the same button eye and glowing violet eye, the same black stitches, but with new, bigger mismatched arms and shoulders sewn on, a leather championship belt and freshly wrapped fists instead of gloves. He throws a huge right hook straight past us in an underground fight cage, chain-link fence buckling behind him and violet sparks bursting off his knuckles, a crowd of shadows cheering outside the fence. Low angle, very dynamic. His face and leading fist are in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red spotlights, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 073. Stitch, the Patchwork Boxer, LV3 · Striver

- This card can attack twice each turn.
- Flavour: "Four hands. No waiting."

Attach the finished LV2.

```
The same character, now an unstoppable giant champion: the same button eye and glowing violet eye, the same black stitches now glowing violet along every seam, and four massive arms, two raised in victory and two clenched ready at his chest, a torn boxing robe hanging off his shoulders like a cape. He stands in the middle of a huge ruined stadium ring under a storm of falling dust and torn paper, the ropes snapped, searchlights crossing behind him. Seen from below the ring, looking up, so he towers over us. His face and the four fists fill the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red stadium lights, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 074. Granny Nightshade, LV1 · Striver

- When deployed: Give one enemy character POISON 100.
- When an enemy character is KO'd: If your Gutter has 3 or more cards, PROMOTE this card.
- Flavour: "Eat up, dear. It's an old recipe."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A tiny hunched old lady with a headscarf, enormous round glasses that glow violet, a hand-knitted shawl with a moth pattern and a sweet, wicked smile, pushing a tartan shopping trolley full of strange potted plants and bubbling jars across a rainy night market. A black cat with violet eyes rides on top of the trolley. She holds out a steaming little cake on a plate to us. Eye level, straight on. Her face and the cake are in the middle of the picture, with market awnings above. Colour scheme: deep violet and electric-purple light, blood-red paper lanterns, bone white, a little sickly green in the steam, and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 075. Granny Nightshade, LV2 · Striver

- At the start of your turn: Give one enemy character POISON 200.
- When an enemy character is KO'd: If your Gutter has 7 or more cards, PROMOTE this card.
- Flavour: "You've gone ever such a funny colour."

Attach the finished LV1.

```
The same character, now standing up straight and much more dangerous: the same huge round glasses glowing violet, the same shawl and wicked smile, her white hair come loose and floating as if under water. She stirs a big iron cauldron with a crooked wooden spoon in the back kitchen of a closed bakery, thorny vines with glowing violet flowers crawling up the shelves, ovens and window frames all around her, the black cat now the size of a dog behind her. Steam curls up into little laughing faces. Three-quarter view from the other side of the cauldron. Her face and hands are in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red oven glow, a little sickly green in the steam, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 076. Granny Nightshade, LV3 · Striver

- At the start of your turn: Give all enemy characters POISON 200.
- This card gains +200 ATK for each POISONED enemy character.
- Flavour: "There. A garden. I always wanted a garden."

Attach the finished LV2.

```
The same character, now a towering queen of poison: the same huge round glasses blazing violet and the same wicked smile, her shawl now a sweeping cloak of moths, a crown of black thorns and violet flowers in her long floating white hair. She sits on a throne of twisted roots that has burst up through the floor of a flooded botanical glasshouse, giant carnivorous flowers opening on both sides of her, a panther-sized black cat at her feet, glass falling from the roof. Seen from low down and straight on, very symmetrical. Her face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red petals and distant sirens, a little sickly green mist, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 077. Mortello, the Vanishing Magician, LV1 · Striver

- When you play a Hustle: PROMOTE this card.
- Flavour: "Pick a card. No, not that one. That one's your death certificate."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A lanky undead street magician in a threadbare tailcoat and a dented top hat, a thin curled moustache, hollow cheeks and glowing violet eyes, performing on an upturned crate at a subway entrance. He fans a ring of black playing cards that float in the air around his bony fingers, one eyebrow raised, his own shadow on the wall behind him taking a bow by itself. Eye level, close. His face and the ring of floating cards are in the middle of the picture, with no readable symbols on the cards. Colour scheme: deep violet and electric-purple light, a blood-red subway lamp, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 078. Mortello, the Vanishing Magician, LV2 · Striver

- When deployed: Return an UNDERWORLD Hustle of your choice from your Gutter to your hand.
- When you play a Hustle: If this card has been on the field for 2 or more of your turns, PROMOTE this card.
- Flavour: "For my next trick I will need a volunteer. You'll do. You're already here."

Attach the finished LV1.

```
The same character, now a famous stage star: the same curled moustache, hollow cheeks and glowing violet eyes, in a sharp new tailcoat with a purple silk lining and a tall shining top hat. On the stage of an old velvet theatre he has just sawn a box in half and stands proudly between the two pieces, his own head and shoulders sticking out of one half and his waving legs out of the other, doves made of violet smoke flying up. Rows of skeleton audience in evening dress clap in the front seats. Seen from the front row. His face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red velvet curtains and footlights, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 079. Mortello, the Vanishing Magician, LV3 · Striver

- This card can't be targeted by your opponent's effects.
- Once per turn, when you play a Hustle: Put an UNDERWORLD character with 4 or less Authority of your choice from your Gutter onto the field in ATK position.
- Flavour: "And now... the whole city."

Attach the finished LV2.

```
The same character, now a grand master of illusion: the same curled moustache and glowing violet eyes, his tailcoat splitting into dozens of ribbons that turn into bats and playing cards, his top hat held out upside down in one hand while an entire miniature city, bridges, towers, trains and all, pours up out of it in a whirl of violet light. He floats in mid-air above a dark harbour, cards spiralling around him in a great ring. Seen from slightly below. His face, the hat and the little city are in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red harbour lights, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 080. Dash, the Headless Courier, LV1 · Striver

- When this card hits your opponent directly: PROMOTE this card.
- Flavour: "Signed, sealed, and nobody's home upstairs."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A headless bicycle courier in a scuffed leather jacket, a messenger bag and fingerless gloves, violet smoke pouring out of the empty collar where the head should be, a battered helmet with a cracked glowing visor tucked under one arm. The courier stands astride a skeletal black racing bike in the middle of a tram crossing, holding a sealed black envelope out to us. Rain, tram wires, blurred headlights behind. Eye level, three-quarter view. The smoking collar, helmet and envelope are in the middle of the picture. Colour scheme: deep violet and electric-purple light, blood-red tail lights, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 081. Dash, the Headless Courier, LV2 · Striver

- This card has SHROUD.
- When this card attacks a leader: PROMOTE this card.
- Flavour: "Next day delivery. Your last one."

Attach the finished LV1.

```
The same character, now on a roaring black motorbike with a ribcage for a fuel tank: the same scuffed leather jacket and messenger bag, the same violet smoke pouring from the empty collar, longer now and streaming back like a mane, the same helmet with the cracked glowing visor hung from the handlebar. The courier leaps the bike off the edge of an unfinished motorway bridge, black envelopes scattering behind like feathers, wheels burning with violet light. Dramatic side view from below with a tilted horizon. The rider and the front of the bike are in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red warning lamps, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 082. Dash, the Headless Courier, LV3 · Striver

- This card has PIERCE.
- When this card hits your opponent directly: Your opponent discards 1 card.
- Flavour: "I never miss an address."

Attach the finished LV2.

```
The same character, now a full headless knight of the road: the same leather jacket under black riding armour, the same helmet with the cracked glowing visor held high in one hand like a lantern, a huge plume of violet fire rising from the empty collar in the shape of a galloping horse. The courier charges straight at us down a tunnel on a monstrous motorbike with a horse's skull for a front, a pack of ghostly riders behind. Straight on, very low, speed lines all around. The rider and the skull are in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep violet and electric-purple light, blood-red tunnel lights, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 083. Rosa, the Last Call · Brawler

- At the end of your turn: HEAL 200.
- Flavour: "On the house, love. You won't be needing your wallet."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A glamorous undead barmaid in her forties with a big swept-up hairdo, a mole, heavy earrings, faint cracks like old porcelain in her pale skin and warm glowing violet eyes, leaning on the counter of a tiny all-night bar and sliding a glowing violet drink across it towards us. Bottles with little ghosts swirling inside line the shelves, and three skeletons in hats sit slumped over the bar behind her. Seen from a bar stool. Her face and the drink are in the middle of the picture, with shelves above and the counter below. Colour scheme: deep violet and electric-purple light, a blood-red neon heart on the wall, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 084. Skeleton Key Sal · Brawler

- When deployed: Destroy one of your opponent's face-down cards.
- Flavour: "Every lock's got a skeleton in it. That's me."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A cheerful skeleton burglar in a black turtleneck, a flat knitted cap and a tool belt, his own index finger filed into the shape of an old key, kneeling at the round steel door of an enormous bank vault. He turns the finger in the lock and looks back over his shoulder at us with a finger of the other hand held to his grinning teeth. Violet light spills from the gap as the vault begins to open. Close three-quarter view. His skull and key-finger are in the middle of the picture. Colour scheme: deep violet and electric-purple light, blood-red alarm lamp, bone white, old brass and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 085. Old Ivory, the Piano Man · Brawler

- IN YOUR GUTTER (once per turn, EXILE this card): Draw 1 card.
- Flavour: "I only take requests from the departed."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. An elderly blind ghost pianist in a white dinner jacket and dark glasses, half see-through, playing a battered upright piano whose keys are finger bones. He leans back smiling, lost in the music, as notes rise from the piano as small violet flames. The place is an empty ballroom with chairs stacked on tables and one spotlight of moonlight. Three-quarter view from beside the piano. His face and hands are in the middle of the picture, with dark ballroom above. Colour scheme: deep violet and electric-purple light, blood-red stage curtain, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 086. Taxidermist Tilly · Brawler

- When this card KOs a character: Deploy a Skeleton token in ATK position.
- Flavour: "Don't think of it as losing. Think of it as posing."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A young woman with thick goggles pushed up into wild curly hair, a long work coat covered in pockets, and a giant curved upholstery needle trailing glowing violet thread, standing proudly in her crowded workshop. All round her are stuffed and mounted creatures sewn from odd parts, an owl with antlers, a crocodile in a waistcoat, all of them turning their glowing eyes to look at us. Eye level, warm and strange, very detailed. Her face and the needle are in the middle of the picture. Colour scheme: deep violet and electric-purple light, blood-red desk lamp, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 087. The Auditor · Brawler

- When deployed: EXILE the 3 newest cards in your opponent's Gutter.
- At the start of your turn: DEBT 1.
- Flavour: "You appear to have been alive without a permit."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A very tall, very thin grey-skinned official in a severe black suit and half-moon spectacles, with four long arms: one stamps a form, one holds a ledger, one a fountain pen and one points at us accusingly. He sits behind a desk the size of a ship in an endless hall of filing cabinets that disappears into the dark, papers drifting like snow. Seen from the visitor's chair, looking up at him. His face and the pointing hand are in the middle of the picture. No readable writing. Colour scheme: deep violet and electric-purple light, blood-red ink and sealing wax, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 088. Hush, the Night Librarian · Brawler

- When this card is attacked: SILENCE the attacker until the end of your next turn.
- Flavour: "Shhh."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A stern ghost librarian with silver hair in a tight bun, a high lace collar and a stitched-shut mouth curved into a small smile, one long pale finger raised to her lips. She floats between towering bookshelves in an old library at midnight, books hanging open in the air around her with violet light spilling from their pages, and a loud street thug behind her clutches his throat as his shout turns into silent dust. Straight on, very still. Her face and raised finger are in the middle of the picture. No readable writing. Colour scheme: deep violet and electric-purple light, a blood-red reading lamp, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 089. Giggles, the Party Clown · Brawler

- When this card is milled or discarded: Deploy a Skeleton token in ATK position.
- Flavour: "I do birthdays, weddings, and the other one."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A round, cheerful undead clown with a cracked white painted face, tiny hat and big ruffled collar, climbing up out of an open street manhole with one arm while the other hand offers a balloon animal made of small bones. A bunch of violet balloons with little skull faces floats above him. Behind him an abandoned funfair with a still Ferris wheel and torn bunting. Eye level with the road surface. His face and the balloon animal are in the middle of the picture. More funny than frightening. Colour scheme: deep violet and electric-purple light, blood-red fairground bulbs, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 090. Gutterjaw, the Drain Beast · Heavy (1 sacrifice)

- When deployed: Send the top 3 cards of your deck to your Gutter.
- This card has PIERCE.
- Flavour: "Mind the gap. The gap has teeth."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A colossal sewer monster heaving itself up through a city street, its mouth a huge round drain grating with iron teeth, its body made of black sludge, broken pipes, shopping trolleys and old bones, small violet eyes burning deep inside. Tarmac slabs tilt and a taxi slides down towards it, water jets bursting from the ground. Seen from street level a safe distance away, so it fills the width of the picture. Its mouth and eyes are in the middle. Colour scheme: deep violet and electric-purple light, blood-red traffic lights, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 091. The Reaper of Seventh Avenue · Heavy (2 sacrifices)

- This card can't be targeted by your opponent's effects.
- COLLATERAL: Once per turn, when this card KOs a character, KO the characters next to the one it KO'd.
- Flavour: "Nothing personal. You were on my way."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. An immense, elegant Grim Reaper in a floor-length tailored black overcoat with a hood, walking slowly down the middle of a wide avenue between skyscrapers, as tall as the street lamps, carrying a scythe whose handle is an uprooted lamp post and whose blade is a curve of pure violet light. Every window he has passed has gone dark behind him, and cars are stopped with their doors open. Straight on, low angle, monumental. The hood with two violet eyes and the glowing blade are in the middle of the picture. A legendary, majestic mood. Colour scheme: deep violet and electric-purple light, a blood-red moon low between the towers, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 092. The Walking Cathedral · Heavy (3 sacrifices)

- This card has TAUNT.
- At the start of your turn: Put the most recent UNDERWORLD character from your Gutter onto the field in DEF position.
- Flavour: "Service is every night. Attendance is permanent."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A gigantic golem made from a ruined gothic cathedral that has stood up and started to walk: two bell towers for shoulders, a great round stained-glass window glowing violet for a chest, flying buttresses for ribs and stone arches for legs, tiny skeletons ringing the bells and waving from its balconies. It steps over a row of terraced houses, bricks and pigeons falling away. Seen from a rooftop at the height of its chest. The glowing window and stone face are in the middle of the picture. Colour scheme: deep violet and electric-purple light, blood-red city glow under it, bone-grey stone and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 093. Dig Two Graves · Hustle

- Send up to 2 UNDERWORLD characters of your choice from your deck to your Gutter.
- Flavour: "One for you. One for whoever told you this was a good idea." (said by Gravekeeper Mott)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Two open graves side by side in a tiny square of garden squeezed between tall apartment blocks, violet light rising out of both like steam, two shovels standing crossed in the heap of earth between them. A pair of skeletal hands climbs out of the left one and shakes hands with a pair climbing out of the right one. Lit windows and washing lines all the way up. Seen from low down at the end of the graves, symmetrical. The two handshaking arms are in the middle of the picture. No living people. Colour scheme: deep violet and electric-purple light, a blood-red lit window, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 094. Skeleton Crew · Hustle

- Deploy 3 Skeleton tokens in ATK position.
- Flavour: "We're a bit short-staffed. Also just short." (said by Bonesy)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Three skeletons on the night shift: one in a hard hat holding a jackhammer, one in a hi-vis vest with a clipboard, one drinking coffee that pours straight through its ribs, all turning to look at us at the same moment under the work lights of a dug-up road at three in the morning. A small cement mixer full of bones turns behind them. Eye level, a group portrait, funny and full of character. All three skulls are in the middle of the picture. Colour scheme: deep violet and electric-purple light, blood-red road lamps, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 095. Blood Bank · Hustle

- HEAL 100 for each card in your Gutter (up to 10).
- Flavour: "Your balance is looking healthy. You aren't." (said by The Embalmer)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. The counter of a grand old marble bank run by the dead: a prim vampire bank clerk with slicked-back hair, sleeve garters and tiny spectacles pushes a silver tray under the brass grille towards us, and on it stands a neat row of small glowing red glass bottles instead of coins. Behind him rows of deposit boxes glow violet from within. Straight on through the grille, close. His face and the tray are in the middle of the picture. No blood outside the bottles. Colour scheme: deep violet and electric-purple light, blood-red glass bottles, old brass, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 096. Cursed Ring · Hustle (Equip, on an enemy)

- Attach this to an enemy character.
- The equipped character loses 800 ATK.
- The equipped character is BRITTLE.
- Flavour: "It won't come off. Neither will we." (said by Lenore, the Grave Bride)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Extreme close-up of a strong man's hand in a leather sleeve, a heavy old silver ring with a laughing skull and a blazing violet stone on one finger. From the ring outwards the skin turns to grey cracking stone, spreading up over the knuckles and wrist, small flakes lifting off into the air, while his other hand pulls at the ring in vain. Dark pawn-shop window with old jewellery behind, out of focus. The ring fills the middle of the picture. Colour scheme: deep violet and electric-purple light, a blood-red pawn-shop sign, bone white, old silver and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 097. Funeral Procession · Hustle (Continuous)

- When played: Draw 1 card.
- Once per turn, when one of your characters is KO'd: Draw 1 card.
- Flavour: "Always room for one more." (said by Pallbearer Pete)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A long line of ghosts and skeletons in black coats and veils walking in step through the pouring rain down a steep cobbled street, all under one endless row of black umbrellas, carrying violet lanterns, following a marching band of skeletons with battered brass instruments at the front. The street winds away behind them up the hill for ever. Seen from in front and slightly above. The band leader's skull and trombone are in the middle of the picture. Colour scheme: deep violet and electric-purple light, blood-red roses on the coats, bone white, old brass and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 098. Dead Ringer · Ambush

- When an enemy attacks one of your UNDERWORLD characters: Give the attacked character UNDEAD.
- Flavour: "You got the wrong one. There's always another one." (said by Mortello, the Vanishing Magician)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A gangster with a baseball bat stands stunned in a hall of cracked fairground mirrors: he has just knocked down a grinning zombie in a striped suit, but every mirror around him shows the same zombie still standing and waving at him, and one of them is already stepping out of its frame. Seen over the gangster's shoulder. The zombie climbing out of the mirror is in the middle of the picture, face to us. Colour scheme: deep violet and electric-purple light, blood-red fairground bulbs, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 099. Sinkhole · Ambush

- When an enemy attacks one of your characters: DOWN the attacker. If you do, DOWN the characters next to it (COLLATERAL).
- Flavour: "The city always collects." (said by Gutterjaw, the Drain Beast)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A whole crossroads collapsing into a perfectly round pit, three tough street fighters tumbling in with their arms flung wide, road signs, a hot-dog cart and a scooter falling with them, while hundreds of skeletal hands reach up out of the violet glow at the bottom to catch them. Seen from directly above at a steep angle, looking down into the pit. The three falling fighters are in the middle of the picture, with the glow below them. Colour scheme: deep violet and electric-purple light, blood-red traffic lights around the edge, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 100. Buried Alive · Ambush

- When an enemy attacks one of your characters: STUN the attacker and negate the attack.
- Flavour: "Knock all you like." (said by The Ferryman)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Seen from inside a glass-lidded coffin looking out: a furious street brawler with a shaved head and a scar bangs both fists on the inside of the glass, his breath fogging it, while outside, looking down at him from the edge of the grave, a row of polite skeletons in top hats lean on their shovels and one tips his hat. Violet moonlight falls through the glass. His face and fists are in the middle of the picture, the skeletons above. Tense but darkly funny. Colour scheme: deep violet and electric-purple light, a blood-red lantern, bone white and charcoal black. Bold comic-book ink linework. Square card art, no text, no border.
```
