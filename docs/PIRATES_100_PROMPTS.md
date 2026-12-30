# Pirates to 100: the last 34 cards, and their art prompts

**Painted on the home PC since (2026-12-30), not by ChatGPT:** the prompts below are only for doing one again. What holds is `docs/card_designs/pirates.json`.
Renamed, as their pictures became something else: "Spyglass Sadie, the Lookout" is now "Sadie Gull-Eye, the Lookout" (083).
Given another ability, so no two cards do the same: Swabbie, the Deckhand (080); Captain Tiny (084); Man Overboard! (099).

Pirates has 66 cards in the game now (Captain Marlow and the Reef King counted). These 34 take it to **100**: numbers 067 to 100.
With them the clan has 13 Strivers (39 cards), 26 Brawlers, 2 leaders, 8 Heavies, 15 Hustles and 10 Ambushes.

What the clan was missing, and gets here: FREEZE, FLYING, HEIST, LIFESTEAL and INFILTRATE, uses for a full hand that aren't
throwing cards away, Ambushes, and more sea life: the clan has only one animal Striver so far.

All 34 have already been played in the rules without art, by CPUs: every effect works, and the numbers are tuned once. They may
still move a little when the finished cards are made (their rules, ready to use: `docs/card_designs/pirates.json`).

| Code | Card | Type | Auth | Rarity | ATK / DEF | Why it's needed |
|---|---|---|---|---|---|---|
| 067 | Cap'n Crackers, the Parrot, LV1 | Striver | 1 | 2 | 400 / 400 | tells you what they're holding, then learns to fly at them |
| 068 | Cap'n Crackers, the Parrot, LV2 | Striver | 4 | 2 | 1700 / 900 |  |
| 069 | Cap'n Crackers, the Parrot, LV3 | Striver | 7 | 2 | 2700 / 1700 |  |
| 070 | Freya, the Icebreaker, LV1 | Striver | 2 | 3 | 900 / 800 | the clan's first FREEZE |
| 071 | Freya, the Icebreaker, LV2 | Striver | 5 | 3 | 1900 / 1900 |  |
| 072 | Freya, the Icebreaker, LV3 | Striver | 8 | 3 | 2900 / 3100 |  |
| 073 | Barnaby, the Hermit Crab, LV1 | Striver | 1 | 1 | 200 / 900 | the more you've PLUNDERED, the bigger the shell |
| 074 | Barnaby, the Hermit Crab, LV2 | Striver | 4 | 1 | 1100 / 2400 |  |
| 075 | Barnaby, the Hermit Crab, LV3 | Striver | 7 | 1 | 2100 / 3600 |  |
| 076 | Moll, the Master Gunner, LV1 | Striver | 2 | 4 | 800 / 500 | turns the cards in your hand into cannonballs |
| 077 | Moll, the Master Gunner, LV2 | Striver | 5 | 4 | 1900 / 1300 |  |
| 078 | Moll, the Master Gunner, LV3 | Striver | 8 | 4 | 2900 / 2300 |  |
| 079 | Eight-Pan Otto, the Ship's Cook | Brawler | 3 | 2 | 1000 / 1800 | a full hand feeds the whole crew |
| 080 | Swabbie, the Deckhand | Brawler | 1 | 1 | 500 / 700 | a cheap card that swaps one you don't need |
| 081 | Inspector Barnacle, the Customs Man | Brawler | 3 | 3 | 1100 / 1700 | takes his cut of their next turn |
| 082 | Stingray Stevie | Brawler | 4 | 3 | 1800 / 1400 | what it takes from them, you keep |
| 083 | Spyglass Sadie, the Lookout | Brawler | 2 | 2 | 700 / 1300 | sees their Hustles coming and helps herself |
| 084 | Captain Tiny | Brawler | 2 | 2 | 800 / 300 | straight between their legs |
| 085 | Duchess Delphine, the Smuggler Queen | Brawler | 5 | 4 | 2100 / 1700 | keeps your hand from ever running dry |
| 086 | Castaway Colin | Brawler | 1 | 1 | 300 / 600 | leaves a Hustle behind when he goes |
| 087 | The Lantern Below | Heavy (1 sacrifice) | 7 | 3 | 2700 / 2800 | they have to come to the light, and the light blinds them |
| 088 | The Figurehead | Heavy (2 sacrifices) | 8 | 3 | 3400 / 3300 | the whole crew fights harder behind her |
| 089 | Charybdis, the Living Whirlpool | Heavy (2 sacrifices) | 9 | 5 | 3700 / 3900 | a Legendary that clears whoever stands ready to attack |
| 090 | Sea Shanty | Hustle | 1 | 2 | - | everyone hits harder this turn, and you draw |
| 091 | Message in a Bottle | Hustle | 1 | 1 | - | finds you the Ambush you need |
| 092 | The Captain's Hat | Hustle (Equip) | 2 | 3 | - | whoever wears it hits harder and brings back a card |
| 093 | Fog Bank | Hustle | 3 | 2 | - | BLIND for a whole row |
| 094 | Fair Shares | Hustle | 1 | 3 | - | a full hand turned into Morale |
| 095 | Iceberg! | Ambush | 2 | 2 | - | the attacker is locked up in ice |
| 096 | Cargo Net | Ambush | 2 | 1 | - | tangles the attacker and brings you a card |
| 097 | Parley | Ambush | 2 | 3 | - | talks its way out, and makes them pay for it |
| 098 | Shark-Infested Waters | Ambush | 2 | 3 | - | everyone who came along gets bitten |
| 099 | Man Overboard! | Ambush | 3 | 2 | - | the attacker is back next turn, and nothing new with it |
| 100 | Davy Jones's Locker | Ambush | 4 | 4 | - | after enough plunder, the attacker is gone for good |

## Using the prompts (ChatGPT)

- **Everything but a LV2 or LV3:** attach one or two finished Pirates cards as the style reference (not the same one every
  time, and not a leader), then paste the prompt.
- **A LV2 or LV3:** its prompt starts "The same character, now...". Attach the finished picture of the level before it. Doing all
  three levels in one chat, one after another, keeps the face the same.
- The card shows a wide window of a square picture: the top and bottom are cut off. Every prompt asks for what matters in the
  middle for that reason. If a head comes out near the top edge, ask: "same picture, camera further back".
- Every prompt has a second colour in it. Keep it: with only teal, a hundred harbours at night all look the same.
- If ChatGPT refuses one, take out the scariest word and try again.
- Upload them to Card Forge 2 in any order: each picture is easy to match to its card.

---

## 067. Cap'n Crackers, the Parrot, LV1 · Striver

- Your opponent's cards are MARKED.
- When you play a Hustle: PROMOTE this card.
- Flavour: "Pieces of eight! He's got pieces of eight! In his LEFT hand!"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A small, scruffy scarlet parrot with a tiny black eyepatch, a chewed tail and a wicked, knowing eye, sitting on the open door of his own cage in a crowded harbour tavern with the cage key in his beak. At the card table right below him a big sailor leans back in horror, holding his cards against his chest, because the parrot has clearly just told everyone what they are. Close, eye level with the parrot. His face and the key are in the middle of the picture, with lanterns above. No readable symbols. Colour scheme: deep sea teal and weathered bronze, scarlet feathers, warm rum-amber light and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 068. Cap'n Crackers, the Parrot, LV2 · Striver

- This card has FLYING.
- When this card hits your opponent directly: PROMOTE this card.
- Flavour: "Who's a pretty boy? ANSWER ME."

Attach the finished LV1.

```
The same character, now a huge, battle-worn macaw as big as a man: the same scarlet feathers, black eyepatch and wicked eye, a three-cornered hat and a cutlass gripped in each claw, swooping down through the rigging of a pirate ship in a storm. Sails tear, ropes snap and three rival sailors throw themselves flat on the deck. Seen from the deck, looking up, very dynamic, wings filling the width. His face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, scarlet feathers, lightning white and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 069. Cap'n Crackers, the Parrot, LV3 · Striver

- This card has FLYING.
- This card has HEIST 1.
- Flavour: "Polly doesn't want a cracker. Polly wants your ship."

Attach the finished LV2.

```
The same character, now a legendary storm bird with wings as wide as a harbour: the same scarlet feathers with lightning running along their edges, the same black eyepatch, now the size of a sail, and the same wicked eye, the three-cornered hat tiny on his head. He rises out of a hurricane holding an entire galleon in his claws like a caught fish, its tiny crew dangling from the ropes, waves like mountains below. Straight on, symmetrical, colossal. His face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, scarlet feathers, lightning white and storm black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 070. Freya, the Icebreaker, LV1 · Striver

- When this card attacks: FREEZE one enemy character.
- When this card Downs a character: PROMOTE this card.
- Flavour: "You call this cold?"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A sturdy, weather-beaten young sailor woman in her twenties with white-blonde braids full of little icicles, a nose red from frost, a thick patched fur coat and a harpoon over one shoulder, rowing a tiny boat alone between towering blue icebergs. A small, round seal pup in a knitted hat sits in the bow like a captain. Her breath hangs in the air and she looks straight at us, unimpressed. Eye level from the water. Her face is in the middle of the picture, with ice and grey sky above. Colour scheme: deep sea teal and weathered bronze, glacier blue, seal-fur white and cold black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 071. Freya, the Icebreaker, LV2 · Striver

- When deployed: FREEZE one enemy character.
- When this card KOs a character: PROMOTE this card.
- Flavour: "It wasn't frozen when I got here."

Attach the finished LV1.

```
The same character, now a feared captain: the same white-blonde braids full of icicles, the same frost-red nose, now with frozen-over goggles on her forehead, the patched fur coat trimmed with silver, and a great two-handed ice axe. She slams the axe into the deck of an enemy ship, and ice races out from it over planks, cannons and boots, freezing a whole crew in mid-shout. The seal, now a big, scarred bull seal in the same knitted hat, roars behind her. Low angle, very dynamic. Her face and the axe are in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, glacier blue, seal-fur white and cold black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 072. Freya, the Icebreaker, LV3 · Striver

- At the start of your turn: FREEZE one enemy character.
- This card gains +300 ATK for each FROZEN enemy character.
- Flavour: "I didn't come to the harbour. I brought the winter to it."

Attach the finished LV2.

```
The same character, now the queen of the frozen sea: the same white-blonde braids, now long and hung with a hundred icicles, the same frost-red nose, a crown of clear ice and a fur cloak that turns into a blizzard. She stands on the bow of a gigantic warship carved out of one iceberg, crashing through the harbour wall of a neon city, and the sea freezes in its waves on both sides. The giant seal in the knitted hat pulls a chain at the bow. From below, straight on, monumental. Her face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, glacier blue, aurora green and cold black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 073. Barnaby, the Hermit Crab, LV1 · Striver

- At the end of your turn: If you've PLUNDERED 2 or more cards this game, PROMOTE this card.
- Flavour: "He's just looking. He's only looking." (said by Bilge)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A small, shy orange hermit crab with long curious eye stalks, one claw much bigger than the other, living in a chipped porcelain teacup with a blue pattern instead of a shell, tiptoeing over a wet harbour quay at night. He has stopped in front of a shop window full of helmets, pots and boxes and is gazing up at them with huge, longing eyes, his reflection beside him. Very close, at the crab's level. His face is in the middle of the picture, with the shop light above. No readable writing. Colour scheme: deep sea teal and weathered bronze, crab orange, teacup blue and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 074. Barnaby, the Hermit Crab, LV2 · Striver

- When this card is attacked: Give the attacker BLEED 200.
- At the end of your turn: If you've PLUNDERED 4 or more cards this game, PROMOTE this card.
- Flavour: "It suits him. Nobody tell him it's ours." (said by Bilge)

Attach the finished LV1.

```
The same character, now as big as a carriage and rather proud: the same orange crab with long curious eye stalks and one claw much bigger than the other, now living in a huge iron-bound treasure chest with coins spilling out of the lid, the chipped blue teacup worn on his head as a hat. He scuttles sideways along a pier at full speed with an entire pirate crew running after him and shouting, one of them dragged along on a rope. Low, dynamic side view. His face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, crab orange, treasure gold and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 075. Barnaby, the Hermit Crab, LV3 · Striver

- This card has TAUNT.
- At the end of your turn: PLUNDER the most recent card from your opponent's Gutter (into your hand).
- Flavour: "WE WERE STILL ON IT." (said by Bilge)

Attach the finished LV2.

```
The same character, now a mountain of a crab, rising out of the bay with the sea pouring off him: the same orange crab with long curious eye stalks and one claw much bigger than the other, now wearing an entire three-masted galleon as his shell, its sails up, lamps lit, cannons firing and its crew clinging to the rails. The chipped blue teacup, tiny, still sits between his eyes. Harbour cranes reach only to his knees. From the quay, looking up, gigantic. His face is in the middle of the picture, with the ship and masts above. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, crab orange, ship-lantern gold and stormy black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 076. Moll, the Master Gunner, LV1 · Striver

- When deployed: SHOCK one enemy character for 500.
- When an enemy character is KO'd: PROMOTE this card.
- Flavour: "Is it supposed to smoke before I light it?"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A small, soot-faced young woman of about twenty with wild red-brown curls tied up in a rag, one eyebrow burned off, huge leather gloves and a grin, sitting astride a ship's cannon that is far too big for her and lighting its fuse with the wrong end of a spoon. The cannon points in a very bad direction, at the ship's own mast, and in the background the captain is running towards her with both arms up. Eye level, warm and funny. Her face and the fuse are in the middle of the picture, with rigging above. Colour scheme: deep sea teal and weathered bronze, powder-flash yellow, copper hair and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 077. Moll, the Master Gunner, LV2 · Striver

- ACTIVATE (once per turn, discard 1 card): SHOCK one enemy character for 1200.
- After this card KOs 2 characters: PROMOTE this card.
- Flavour: "I can hit a coin at half a mile. The coin and the street."

Attach the finished LV1.

```
The same character, now one of the best shots on the seven seas: the same wild red-brown curls tied up in a rag, soot-faced, one eyebrow still missing, the same huge leather gloves, now in a long coat lined with cannonballs like medals, carrying a ship's cannon under each arm as if they were handbags. She walks out of the smoke of a broken harbour gate firing both at once, shells flying straight past us left and right. Straight on, low, powerful. Her face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, powder-flash yellow, copper hair and smoky black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 078. Moll, the Master Gunner, LV3 · Striver

- ACTIVATE (once per turn, discard 1 card): SHOCK all enemy characters for 1200.
- This card has PIERCE.
- Flavour: "Everybody, cover your ears. Not you."

Attach the finished LV2.

```
The same character, now a living broadside: the same wild red-brown curls, now whipping in the blast, the same soot-faced grin and missing eyebrow, the same huge leather gloves raised like a conductor's hands. Behind her back opens a fan of forty floating golden cannons in three rows like a peacock's tail, all of them firing at the same moment out over a burning sea, their smoke making a great wreath around her. She stands on the stump of a mast. Straight on, symmetrical, spectacular. Her face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: deep sea teal and weathered bronze, powder-flash yellow, copper hair and night-sea black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 079. Eight-Pan Otto, the Ship's Cook · Brawler

- At the end of your turn: HEAL 100 for each card in your hand (up to 6).
- Flavour: "Soup? Soup. Soup. Soup. Soup. Soup. Soup. Soup."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A big, blushing purple octopus in a tall white chef's hat and a striped apron, working in a cramped, steamy ship's galley with a different thing in each of his eight arms: a frying pan, a ladle, an egg, a pepper mill, a cutlass slicing a pumpkin, a cat he is stroking, a teacup, and a slap for a sailor's sneaking hand. Everything swings with the waves. Eye level, very detailed and cheerful. His face is in the middle of the picture, with pots hanging above. Colour scheme: deep sea teal and weathered bronze, octopus purple, copper pans and lamp-lit black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 080. Swabbie, the Deckhand · Brawler

- When deployed: Draw 1 card, then discard 1 card.
- Flavour: "I just cleaned that."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A lanky, sulking deckhand of about twenty with sticking-out ears, a striped jersey and rolled-up trousers, leaning on a mop on the deck of a pirate ship he has polished to a perfect mirror. Behind him, over the rail, a gang of thirty dripping, muddy, seaweed-covered pirates has just climbed aboard and walks straight across it. His expression says everything. Eye level, straight on, comic. His face and the mop are in the middle of the picture, with rigging and gulls above. Colour scheme: deep sea teal and weathered bronze, soap-bubble teal, sunset pink and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 081. Inspector Barnacle, the Customs Man · Brawler

- When deployed: TAX 1.
- When this card hits your opponent directly: TAX 1.
- Flavour: "Anything to declare? You do now."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A smug, round customs officer whose face, hat and brass-buttoned coat are crusted all over with real barnacles and little mussels, sitting behind a rotten desk in the middle of a gangplank so that nobody can pass. He stamps an octopus arm with a wet rubber stamp while weighing a rival gangster's wallet on a brass scale with the other hand. A long queue of furious travellers with suitcases. Straight on, from the front of the queue. His face and the stamp are in the middle of the picture. No readable writing. Colour scheme: deep sea teal and weathered bronze, verdigris brass, navy blue and foggy black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 082. Stingray Stevie · Brawler

- This card has LIFESTEAL.
- Flavour: "He doesn't swim to you. The sea sort of leans."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A suave, dangerous man-ray with a wide, flat, spotted ray's body draped around his shoulders like a rich cloak, gills on his neck, a long barbed tail curling over his head and rings on his webbed fingers, gliding between the pillars of a sunken nightclub with drowned tables, a disco ball and shoals of silver fish. He kisses a glowing pearl he has just taken from a stunned diver. From slightly below, elegant. His face is in the middle of the picture, with light rays from the surface above. Colour scheme: deep sea teal and weathered bronze, pearl pink, deep teal water and sunken black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 083. Spyglass Sadie, the Lookout · Brawler

- Once per turn, when your opponent plays a Hustle: PLUNDER the top card of your opponent's deck (into your hand).
- Flavour: "Ship ahoy! And it's got snacks!"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A tiny, wiry woman in her seventies with a tanned, wrinkled face, one enormous eye behind the lens of a very long brass telescope and a grey plait that flies out sideways in the wind, tied by the waist to the top of a mast high above a stormy sea. She points down at a far-off ship with a chicken leg. The deck below is as small as a matchbox. Dizzying view from beside her, looking down. Her face and the telescope are in the middle of the picture, with storm clouds above. Colour scheme: deep sea teal and weathered bronze, polished brass, sea-foam white and storm black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 084. Captain Tiny · Brawler

- This card has INFILTRATE.
- Flavour: "Who said that? DOWN HERE."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A furious little pirate captain no taller than a boot, with an enormous feathered hat, a huge curled black beard he has to throw over his shoulder and a sword made from a dinner fork, charging at full speed between the legs of a row of giant, confused guards on a jetty at night. He has already tied two of them together by their shoelaces and they are beginning to topple. At ground level, very dynamic. His face and fork are in the middle of the picture, with huge boots on both sides. Colour scheme: deep sea teal and weathered bronze, plum-coloured feather, torch orange and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 085. Duchess Delphine, the Smuggler Queen · Brawler

- At the start of your turn: If you have 4 or fewer cards in hand, PLUNDER the top card of your opponent's deck (into your hand).
- Once per turn, when this card KOs a character: Draw 1 card.
- Flavour: "It fell off a ship, darling. I was holding the ship."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. An elegant smuggler in her forties with dark skin, a tall powdered wig with a model ship sailing in it, a beauty spot and a wide emerald silk gown, seated on a mountain of stolen goods in a secret sea cave: paintings, a grand piano, a stuffed giraffe, crates and a whole streetcar. She fans herself, and with the other hand holds a jewelled pistol loosely in her lap. Rowing boats unload more below. Straight on, luxurious. Her face is in the middle of the picture, with the cave roof above. No readable writing. Colour scheme: deep sea teal and weathered bronze, emerald silk, candle gold and cave black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 086. Castaway Colin · Brawler

- When this card is KO'd: Search your deck for a PIRATES Hustle and add it to your hand.
- Flavour: "I've named the coconuts. That one's you."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A sunburnt castaway with a beard down to his knees, a shirt made of palm leaves and slightly mad, very friendly eyes, sitting on an island hardly bigger than a table with a single palm tree, in the middle of a busy modern harbour at night: ferries, cranes and neon skyscrapers pass close behind him and he has not noticed any of them. Around him sit six coconuts with painted faces and hats at a tea party. Eye level from the water. His face is in the middle of the picture, with the palm leaves above. No readable writing. Colour scheme: deep sea teal and weathered bronze, coconut brown, neon turquoise and night-sea black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 087. The Lantern Below · Heavy (1 sacrifice)

- This card has TAUNT.
- When this card is attacked: BLIND the attacker.
- Flavour: "Follow the light. Everyone does."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Seen from inside black deep water: a small, warm, beautiful golden light with a tiny rowing boat of enchanted sailors reaching out for it, and behind it, only just visible, the colossal face of an anglerfish as big as a cathedral, needle teeth like a forest, one milky eye the size of a house, the light hanging from its brow. Bubbles, wreckage caught between the teeth. Straight on, huge difference in size, frightening and beautiful. The light and the great face behind it are in the middle of the picture. Colour scheme: deep sea teal and weathered bronze, one warm golden light, abyss blue and deep black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 088. The Figurehead · Heavy (2 sacrifices)

- Your other PIRATES characters gain +300 ATK.
- Flavour: "She got tired of pointing. Now she walks."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A titanic carved wooden ship's figurehead, a stern woman with flowing wooden hair, faded blue and gold paint, a trident and a split across one cheek, who has torn herself off the bow of a wreck and strides through a harbour with the splintered front of the ship trailing behind her like a royal cloak. Little pirates cheer from the ropes in her hair and barnacles cover her feet. From the quay, looking up, majestic. Her face is in the middle of the picture, with gulls and clouds above. Colour scheme: deep sea teal and weathered bronze, faded paint blue, old gold and stormy black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 089. Charybdis, the Living Whirlpool · Heavy (2 sacrifices)

- When deployed: Return all enemy characters in ATK position to their owners' hands.
- This card can't be targeted by your opponent's effects.
- Flavour: "The sea has a mouth. You were standing on the lip."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. An immense whirlpool in the middle of a city harbour, seen from above at an angle, and in its throat a giant, terrible, beautiful face made of dark green water with a mouth of spinning rocks and broken masts, hair of foam streaming round and round the rim. Ships, containers, a bridge and a lighthouse slide down its walls, and one small pirate ship sails boldly along the very edge with all its flags up. Overwhelming, spiralling lines. The face is in the middle of the picture, with city lights at the top edge. Colour scheme: deep sea teal and weathered bronze, foam white, bottle green and abyss black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 090. Sea Shanty · Hustle

- RALLY 300.
- Draw 1 card.
- Flavour: "And it's HEAVE. And it's HO. And it's mostly HO."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A whole pirate crew of every shape and size sings at the top of their lungs while hauling one enormous rope together across a wet deck, leaning back at the same angle, mouths wide open: a giant with a tiny concertina, a skeleton with a violin, a mermaid beating a barrel, a dog howling. The song itself curls round them as a glowing ribbon of water that lifts the ship over a wave. From the front of the rope, strong depth. The front singer's face is in the middle of the picture, with sails above. No lettering or notes. Colour scheme: deep sea teal and weathered bronze, rum-lantern amber, sea-foam white and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 091. Message in a Bottle · Hustle

- Search your deck for a PIRATES Ambush and add it to your hand.
- Flavour: ""Help. I am in a bottle factory.""

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Close to the surface of a calm sea at night: a green glass bottle bobs half under water with a rolled, wax-sealed note inside that glows warmly like a lamp, and around it a crowd of curious creatures has gathered, a seahorse with a monocle, two crabs arguing, a big old turtle, a ring of small silver fish, all lit by it. Above the water, far away, the lights of a harbour. Split view, half under and half above the water. The bottle is in the middle of the picture. No readable writing. Colour scheme: deep sea teal and weathered bronze, bottle green, warm parchment glow and night-sea black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 092. The Captain's Hat · Hustle (Equip)

- The equipped character gains +500 ATK.
- The equipped character has HEIST 1.
- Flavour: "It's not the hat that makes the captain. It's this hat, though."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A magnificent, battered black captain's hat with a huge torn feather, gold braid, a bullet hole and a small skull with ruby eyes, floating down through a beam of light onto the head of a completely ordinary, astonished ship's boy of about twenty with a bucket. In the giant shadow he throws on the sail behind him he is already a broad-shouldered legend with a sword and a coat in the wind. Straight on, slightly from below. The hat and his face are in the middle of the picture, with the shadow above. Colour scheme: deep sea teal and weathered bronze, ruby red, gold braid and lamplit black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 093. Fog Bank · Hustle

- BLIND all enemy characters.
- Draw 1 card.
- Flavour: "I can't see my hand in front of my... whose hand is this?"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A harbour street swallowed by thick, slow, silver-green fog that has the shape of a huge sleeping sea monster curled around the lamp posts. Out of it stumble five big gangsters with outstretched arms, one shaking hands politely with a statue, one about to step off the quay, two pointing weapons at each other's noses. Behind them a row of pirates tiptoes past with their sacks, grinning. Eye level, quiet and comic. The front gangster's blind, worried face is in the middle of the picture, with foggy lamps above. Colour scheme: deep sea teal and weathered bronze, silver mist, one warm lamp and foggy black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 094. Fair Shares · Hustle

- HEAL 200 for each card in your hand (up to 6).
- Flavour: "One for you, one for me. Two for you... one, two for me."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Around an upturned barrel in a sea cave, six pirates watch with their chins almost on the barrel top as a cunning old quartermaster with an abacus and a gold earring deals out a great heap of treasure into six neat piles, and a seventh, much bigger one behind his own back which only we can see. A monkey in a waistcoat has noticed too and holds out its hand. Candlelight on greedy, happy faces. Eye level, very close. The quartermaster's face and hands are in the middle of the picture, with the cave above. No readable writing. Colour scheme: deep sea teal and weathered bronze, candle gold, sapphire blue and cave black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 095. Iceberg! · Ambush

- When an enemy attacks one of your characters: FREEZE the attacker and negate the attack.
- Flavour: "I spy with my little eye something beginning with... oh no." (said by Freya)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. The deck of a fast enemy warship at the moment of impact: a wall of jagged blue ice has burst up through the bow, and a charging pirate hunter with a raised sword is already frozen solid inside it in the middle of his war cry, only his moustache and one furious eye still moving. His crew slides across the tilting deck towards us with a loose cannon behind them. A polar bear on top of the iceberg looks down politely. Dynamic, tilted. The frozen man's face is in the middle of the picture, with the ice above. Colour scheme: deep sea teal and weathered bronze, glacier blue, one red flare and cold black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 096. Cargo Net · Ambush

- When an enemy attacks one of your characters: The attacker loses 600 ATK for this Brawl.
- When an enemy attacks one of your characters: Draw 1 card.
- Flavour: "What a catch. Throw it back."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A huge, bearded brute with two axes hangs upside down in a dripping cargo net swinging from a harbour crane, squeezed together with a dozen very annoyed fish, a boot, an anchor and a swordfish that is far too close to his backside. Through the ropes his red face glares straight at us. Down on the quay the crane driver, a little old woman with a pipe, tips her cap. Eye level with the net, comic. His upside-down face is in the middle of the picture, with the crane hook above. Colour scheme: deep sea teal and weathered bronze, fish silver, buoy orange and wet black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 097. Parley · Ambush

- When an enemy attacks one of your characters: Switch the attacker to DEF position and negate the attack. If you do, DEBT 2.
- Flavour: "I believe the word you're looking for is "ow". Shall we talk?"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Two rival captains sit at a tiny, elegant tea table that has been set up exactly on the plank between their two ships, high above snapping sharks. One, a massive warrior, holds a miniature porcelain cup between finger and thumb and looks worried at the long contract he has just signed; the other, a charming woman in a white wig and eyepatch, pours him more tea and smiles. Both crews lean over the rails, holding their breath. Straight on, symmetrical. The two captains are in the middle of the picture, with crossed sails above. No readable writing. Colour scheme: deep sea teal and weathered bronze, porcelain white, rose pink sunset and deep-water black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 098. Shark-Infested Waters · Ambush

- When an enemy attacks one of your characters: Give all enemy characters BLEED 300 and negate the attack.
- Flavour: "They're more scared of you than you are of... no. No, they aren't."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A long, flooded city street at night with water up to the car roofs: a gang of raiders wades through it with weapons over their heads towards us, and only the last of them has turned round and seen what follows, a whole avenue of shark fins cutting through the reflections of the neon lights, a dozen, twenty, more. One fin has a tiny pirate flag. In front the leader still grins confidently. Low, just above the water, strong perspective. The leader's face is in the middle of the picture, with street lights above. No readable writing. Colour scheme: deep sea teal and weathered bronze, neon coral reflections, shark grey and flood black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 099. Man Overboard! · Ambush

- When an enemy attacks one of your characters: Put the attacker on top of its owner's deck.
- Flavour: "Splash. Every time. It never gets old."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A muscular raider in golden armour has lunged with his spear, the clever pirate in front of him has simply taken one step aside, and he sails over the ship's rail in a beautiful arc, arms and legs spread, his face just beginning to understand. Far below, a circle of water is already waiting, with a duck looking up. The crew on deck holds up numbered score paddles without readable numbers. Side view, frozen moment, a lot of empty air under him. His face is in the middle of the picture, with sky above. Colour scheme: deep sea teal and weathered bronze, golden armour, sky turquoise and deep-water black. Bold comic-book ink linework. Square card art, no text, no border.
```

## 100. Davy Jones's Locker · Ambush

- When an enemy attacks one of your characters: If you've PLUNDERED 3 or more cards this game, EXILE the attacker.
- Flavour: "Number four hundred and six. Mind the hinge."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. On the sea floor stands an endless, crooked wall of rusty school-style lockers covered in coral and stretching away into the dark on both sides, one of them wide open and full of green light. An ancient, giant drowned caretaker with a crab-claw hand, a beard of seaweed and a ring of a thousand keys is calmly pushing a struggling armoured raider into it with one finger. Bubbles, a lost shoe, a watching moray eel. Straight on, eerie and funny. The caretaker's face and the open locker are in the middle of the picture. No readable numbers or writing. Colour scheme: deep sea teal and weathered bronze, ghost-light green, rust orange and abyss black. Bold comic-book ink linework. Square card art, no text, no border.
```
