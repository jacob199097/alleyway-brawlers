# Neutral to 50: 30 more cards, and their art prompts

**Painted on the home PC since (2026-12-30), not by ChatGPT:** the prompts below are only for doing one again. What holds is `docs/card_designs/neutral.json`.
Renamed, as their pictures became something else: "Boots, the Alley Cat" is now "Bandit, the Alley Raccoon" (021, 022, 023).
Given another ability, so no two cards do the same: Wrecking Ball Wanda (038).

Neutral has 20 cards in the game now (`docs/NEUTRAL_PROMPTS.md`). These 30 take it to **50**: numbers 021 to 050. With them it has
3 Strivers (9 cards), 19 Brawlers, 4 Heavies, 10 Hustles (two of them Equips, one Continuous) and 8 Ambushes, and still no leader,
starter or pack of its own.

A Neutral card has to be useful in **any** clan's deck, so these fill what was missing: Neutral's first Strivers, CLEANSE (an answer to
whatever the clans put on you), help for anybody's Strivers, getting any card back, and a Legendary for every deck. As before they
use none of the clans' own keywords, and are meant to be a touch weaker than clan cards.

All 30 have already been played in the rules without art, by CPUs, in decks of all six clans: every effect works, and the numbers are
tuned once. They may still move a little when the finished cards are made (their rules, ready to use: `docs/card_designs/neutral.json`).

| Code | Card | Type | Auth | Rarity | ATK / DEF | Why it's needed |
|---|---|---|---|---|---|---|
| 021 | Boots, the Alley Cat, LV1 | Striver | 1 | 3 | 300 / 400 | Neutral's first Striver: hard to catch, and always on its feet |
| 022 | Boots, the Alley Cat, LV2 | Striver | 4 | 3 | 1500 / 1200 |  |
| 023 | Boots, the Alley Cat, LV3 | Striver | 8 | 3 | 2600 / 2300 |  |
| 024 | Josie Six-Strings, the Busker, LV1 | Striver | 1 | 2 | 200 / 700 | grows with her audience: for decks that fill the field |
| 025 | Josie Six-Strings, the Busker, LV2 | Striver | 4 | 2 | 1300 / 1600 |  |
| 026 | Josie Six-Strings, the Busker, LV3 | Striver | 7 | 2 | 2400 / 2400 |  |
| 027 | Norman Nobody, LV1 | Striver | 2 | 4 | 300 / 400 | the underdog: he has to be knocked down first |
| 028 | Norman Nobody, LV2 | Striver | 4 | 4 | 1200 / 1300 |  |
| 029 | Norman Nobody, LV3 | Striver | 8 | 4 | 2700 / 2300 |  |
| 030 | Big Vern, the Vending Machine | Brawler | 1 | 1 | 0 / 1100 | something cheap to stand behind that pays when kicked |
| 031 | Lottie Suds, the Launderette Lady | Brawler | 2 | 2 | 800 / 1300 | CLEANSE: every deck can wash off what the clans do to it |
| 032 | Spray, the Graffiti Kid | Brawler | 3 | 2 | 1300 / 800 | an answer to face-down cards |
| 033 | Coach Duggan | Brawler | 3 | 3 | 1000 / 1400 | helps the Strivers of any clan |
| 034 | Mabel and Her Pigeons | Brawler | 3 | 1 | 1000 / 1500 | a common card that spoils one big attack |
| 035 | Mo, the Night Cabbie | Brawler | 4 | 3 | 1100 / 1100 | brings a small friend of any clan with him |
| 036 | The Landlord | Brawler | 5 | 3 | 1600 / 2000 | everything gets dearer for the other side |
| 037 | Tow-Truck Tina | Brawler | 6 | 3 | 2200 / 1600 | an answer to somebody who hides in DEF |
| 038 | Wrecking Ball Wanda | Heavy (1 sacrifice) | 7 | 4 | 2700 / 2200 | clears away what they have put down |
| 039 | The Alley, Awake | Heavy (2 sacrifices) | 9 | 5 | 3200 / 3800 | a Legendary for any deck: the place itself takes your side |
| 040 | Block Party | Hustle | 2 | 2 | - | better the more people come |
| 041 | Garage Sale | Hustle | 1 | 1 | - | finds the card you need in any deck |
| 042 | Second Wind | Hustle | 3 | 3 | - | one more attack from whoever has already had theirs |
| 043 | Lost and Found | Hustle | 2 | 3 | - | gets back any card, of any clan |
| 044 | Steel-Toe Boots | Hustle (Equip) | 2 | 2 | - | an Equip that gets through a wall |
| 045 | Road Works | Hustle (Continuous) | 3 | 3 | - | slows down whoever comes next, turn after turn |
| 046 | Trash Can Lid | Ambush | 1 | 1 | - | the cheapest way to keep somebody standing |
| 047 | Banana Peel | Ambush | 2 | 1 | - | the oldest trick there is |
| 048 | Car Alarm | Ambush | 2 | 2 | - | gets the whole side back on its feet |
| 049 | Open Manhole | Ambush | 4 | 3 | - | sends the attacker home the long way |
| 050 | Noise Complaint | Ambush | 3 | 3 | - | nobody gets to use their tricks tonight |

## Using the prompts (ChatGPT)

- **Everything but a LV2 or LV3:** attach one or two finished cards as the style reference, Neutral ones or any
  clan's (not the same one every time), then paste the prompt.
- **A LV2 or LV3:** its prompt starts "The same character, now...". Attach the finished picture of the level before it. Doing all
  three levels in one chat, one after another, keeps the face the same.
- The card shows a wide window of a square picture: the top and bottom are cut off. Every prompt asks for what matters in the
  middle for that reason. If a head comes out near the top edge, ask: "same picture, camera further back".
- Every prompt has a second colour in it. Keep it: with only grey and orange, fifty alleys at night all look the same.
- If ChatGPT refuses one, take out the scariest word and try again.
- Upload them to Card Forge 2 in any order: each picture is easy to match to its card.

---

## 021. Boots, the Alley Cat, LV1 · Striver

- This card can't be attacked while you control another character that can be.
- When this card hits your opponent directly: PROMOTE this card.
- Flavour: "It followed me home. Then it charged rent." (said by Norman Nobody)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A tiny scruffy black kitten with four white paws, enormous amber eyes and one ear that will not stand up, sitting in a soggy cardboard box among overflowing bins in a narrow alley at night. It hisses with all its might at three huge guard dogs, and its shadow on the brick wall behind it, thrown by a streetlight, is the shadow of a gigantic panther. The dogs are looking at the shadow. Eye level with the kitten, close. Its face is in the middle of the picture, with the big shadow above. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, amber cat-eye gold and clean paw white. Bold comic-book ink linework. Square card art, no text, no border.
```

## 022. Boots, the Alley Cat, LV2 · Striver

- When deployed: This card gains SHIELD.
- When this card KOs a character: PROMOTE this card.
- Flavour: "Nine lives. Spent two on Tuesday."

Attach the finished LV1.

```
The same character, now a lean, battle-scarred full-grown tomcat: the same black fur, the same four white paws, amber eyes and bent ear, with a notch bitten out of it, a scar over the nose and a stolen spiked dog collar round the neck. It walks along the top of a fence towards us with its tail up, completely relaxed, while a boot, a bottle and a dustbin lid thrown from the windows all miss it by a whisker. Low camera, looking slightly up. Its face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, amber cat-eye gold and moonlit slate blue. Bold comic-book ink linework. Square card art, no text, no border.
```

## 023. Boots, the Alley Cat, LV3 · Striver

- At the start of your turn: This card gains SHIELD.
- This card can't be targeted by your opponent's effects.
- Flavour: "There is one law in this alley, and it is asleep on the bonnet of your car."

Attach the finished LV2.

```
The same character, now the king of the alley: a colossal black tomcat as big as a truck, the same four white paws, amber eyes and bent, notched ear, the old spiked collar now a crown tipped over one eye. It lies across the roofs of two crushed cars like a lion on a rock, one paw hanging down, and hundreds of glowing cat eyes watch with it from every window, pipe and fire escape. In front, very small, three gangsters take off their hats. Straight on, majestic. Its face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, amber cat-eye gold, royal red neon and deep night blue. Bold comic-book ink linework. Square card art, no text, no border.
```

## 024. Josie Six-Strings, the Busker, LV1 · Striver

- At the end of your turn: If you control 2 or more other characters, PROMOTE this card.
- When you deploy another character: HEAL 100.
- Flavour: "Two coins and a button. Best night yet." (said by Josie)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A cheerful girl of about sixteen with brown skin, freckles, a gap in her teeth and a cloud of curly hair under a yellow knitted hat, sitting on an upturned bucket on a wet street corner and playing a home-made guitar built from a cigar box and a broom handle. In the open suitcase at her feet lie two coins and a button. Her only listeners are a pigeon, a rat and a lamp post that seems to be leaning in. Eye level, warm. Her face is in the middle of the picture, with the streetlight above. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, sunny knitted yellow and puddle teal. Bold comic-book ink linework. Square card art, no text, no border.
```

## 025. Josie Six-Strings, the Busker, LV2 · Striver

- At the start of your turn: RALLY 200.
- When you play a Hustle: PROMOTE this card.
- Flavour: "Turn it up. The neighbours already hate us." (said by Josie)

Attach the finished LV1.

```
The same character, now in her early twenties, taller and louder: the same freckles, gap in her teeth, cloud of curly hair and yellow knitted hat, now with a patched leather jacket and a battered red electric guitar plugged into a wall of mismatched old amplifiers and a street light. She hits a chord in the middle of a jump, the shop windows behind her bulge with the noise, and a crowd of dockers, punks and grandmothers fills the narrow street with its fists in the air. Low camera, electric. Her face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, sunny knitted yellow, guitar red and amplifier orange. Bold comic-book ink linework. Square card art, no text, no border.
```

## 026. Josie Six-Strings, the Busker, LV3 · Striver

- When deployed: HEAL 800.
- At the start of your turn: RALLY 400.
- Flavour: "THIS ONE GOES OUT TO THE PIGEON." (said by Josie)

Attach the finished LV2.

```
The same character, now a rock star of about thirty-five at the height of her powers: the same freckles, gap-toothed grin, huge curly hair and faded yellow knitted hat, in a long coat sewn from old concert tickets, standing on the roof of a double-decker bus that has stopped across a crossroads. In her hands is the very first cigar-box guitar, now shining, one arm swings down on it, and beams of light burst out of the strings over an endless sea of raised hands and lighters. On her shoulder sits the pigeon. From the crowd, looking up. Her face is in the middle of the picture. A completely new pose and background. Keep the same face, the same details and the same art style as the attached image. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, sunny knitted yellow, stage magenta and warm lighter flames. Bold comic-book ink linework. Square card art, no text, no border.
```

## 027. Norman Nobody, LV1 · Striver

- When this card is Downed: PROMOTE this card.
- Flavour: "Excuse me. I believe that was my hat." (said by Norman)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A thin, polite office clerk of about thirty with side-parted mousy hair, round glasses mended with tape, a brown cardigan and a bow tie, sitting on the wet ground of an alley where he has just been knocked over, his papers and his lunch flying everywhere and a broken black umbrella in his hand. Three very large thugs laugh above him. He is pushing his glasses back up his nose with one finger, and for the first time in his life he is annoyed. Eye level with him, close. His face is in the middle of the picture, with the thugs above cut off at the shoulders. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, cardigan brown, paper white and a cold teal neon sign. Bold comic-book ink linework. Square card art, no text, no border.
```

## 028. Norman Nobody, LV2 · Striver

- Once per turn, when this card is Downed: It stands back up.
- When this card KOs a character: PROMOTE this card.
- Flavour: "I have taken an evening class." (said by Norman)

Attach the finished LV1.

```
The same character, now with rolled-up sleeves and a black eye: the same side-parted mousy hair, taped round glasses and bow tie, the cardigan tied round his waist and his knuckles wrapped in his own office paperwork. He gets up off the floor of an underground boxing hall for what is clearly not the first time, one hand on the rope, the mended umbrella in the other, while his enormous opponent lets his gloves sink and looks worried. Chalk marks on the wall behind count how often he stood up again. Low camera, dogged. His face is in the middle of the picture. A completely new pose and background. No readable writing. Keep the same face, the same details and the same art style as the attached image. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, cardigan brown, boxing-ring red and dusty lamp yellow. Bold comic-book ink linework. Square card art, no text, no border.
```

## 029. Norman Nobody, LV3 · Striver

- This card has BRACE 300.
- When this card attacks: It gains +200 ATK for each enemy character (up to 5) for this Brawl.
- Flavour: "Nobody beat them. All forty of them." (said by The Doorman)

Attach the finished LV2.

```
The same character, now a calm legend: the same side-parted mousy hair, now grey at the temples, the same round glasses mended with tape and bow tie, in a perfectly pressed charcoal suit with the brown cardigan underneath. He walks out of the smoke of a completely wrecked street towards us and opens his old black umbrella against the rain, and behind him forty huge thugs lie in tidy rows with their hats on their chests. One of them holds up his lost lunch box to him. Straight on, wide, very quiet. His face is in the middle of the picture. A completely new pose and background. No readable writing. Keep the same face, the same details and the same art style as the attached image. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, cardigan brown, umbrella black and one warm lit window. Bold comic-book ink linework. Square card art, no text, no border.
```

## 030. Big Vern, the Vending Machine · Brawler

- When this card is attacked: HEAL 200.
- Flavour: "Kick it on the left. No. The other left."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. An old, dented, slightly leaning snack machine with a glowing front that looks exactly like a grumpy face: two round lamps for eyes, a coin slot for a nose and a big hatch for a mouth. It stands in the dark corner of an alley chained to the wall. A furious thug has just kicked it and is hopping about holding his foot, and the hatch has opened by itself and spits an avalanche of cans, crisps and one hot pie at a delighted old lady with a shopping bag. Eye level, funny. The machine's face is in the middle of the picture. No readable writing on anything. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, machine-light mint green and candy red. Bold comic-book ink linework. Square card art, no text, no border.
```

## 031. Lottie Suds, the Launderette Lady · Brawler

- When deployed: CLEANSE your other characters.
- When deployed: HEAL 300.
- Flavour: "Blood, ink or curse, dear? It's a different programme." (said by Lottie)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A sturdy, warm-hearted woman of about sixty with pink rollers in her grey hair, a flowered apron, rubber gloves and forearms like a wrestler, standing in the doorway of an all-night launderette. She pulls a huge, embarrassed gangster out of a washing machine by his collar, spotless and steaming, while purple smoke, green slime and small angry sparks run out of the machine and down the drain. A queue of dirty fighters in towels waits behind her. Eye level, cosy. Her face is in the middle of the picture. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, soap-bubble pink and clean launderette white. Bold comic-book ink linework. Square card art, no text, no border.
```

## 032. Spray, the Graffiti Kid · Brawler

- When deployed: Destroy one of your opponent's face-down cards. If you do, draw 1 card.
- Flavour: "Found your trap. Signed it." (said by Spray)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A wiry seventeen-year-old with light-brown skin, a shaved side parting, a paint-splashed gas mask pushed up on the forehead and a hoodie with every colour on it, hanging upside down by the knees from a fire escape. With a spray can in each hand they have just covered a hidden trap in the alley wall, bear trap, tripwire and camera, with a huge laughing painted monster face, and the man who was hiding behind it peers out covered in pink. Dynamic, slightly tilted. The kid's grinning face is in the middle of the picture, with the fire escape above. The graffiti shows only pictures, no letters. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, hot spray-paint pink, lime and turquoise. Bold comic-book ink linework. Square card art, no text, no border.
```

## 033. Coach Duggan · Brawler

- Once per turn, when you PROMOTE a Striver: Draw 1 card.
- When deployed: One of your other characters gains +300 ATK and +300 DEF permanently.
- Flavour: "Again. Again. Again. ...Lovely. Again." (said by Coach Duggan)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A short, square old boxing coach with a flat broken nose, white stubble, a towel round his neck, a stopwatch and a grey tracksuit that has seen forty winters, standing in the corner of a shabby backstreet gym. He shouts happily up at an exhausted young giantess three heads taller than him, one finger on her nose, while holding a punch bag still behind him with the other hand as somebody else hits it. Steam on the windows, old photographs on the wall. Eye level, full of affection. His face is in the middle of the picture. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, leather-glove red and gym-lamp yellow. Bold comic-book ink linework. Square card art, no text, no border.
```

## 034. Mabel and Her Pigeons · Brawler

- When deployed: BLIND one enemy character.
- Flavour: "They remember faces, you know. They remember yours." (said by Mabel)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A tiny, very old woman in seven coats and a hat with a nest in it, sitting on a park bench under a streetlamp with a paper bag in her lap, smiling sweetly straight at us. She has just pointed one finger to the side, and a roaring grey cloud of two hundred pigeons has turned as one and swallowed a big armoured thug whole: only his boots and one waving glove stick out. A single white pigeon on her shoulder also looks at us. Eye level, funny and a little sinister. Her face is in the middle of the picture. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, pigeon grey with shimmering green and violet necks. Bold comic-book ink linework. Square card art, no text, no border.
```

## 035. Mo, the Night Cabbie · Brawler

- When deployed: Put a character with 2 or less Authority of your choice from your deck onto the field in ATK position.
- Flavour: "I know a short cut." (said by Mo)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A big, relaxed man of about forty-five with dark brown skin, a trimmed beard, a tweed cap and a toothpick, leaning out of the window of a battered yellow taxi that has just come sliding sideways through a burning barricade as if it were nothing. On the back seat a passenger with wide eyes is holding on to everything at once, and the door is already swinging open to let him out into the middle of a street fight. Sparks, rain, a swinging toy on the mirror. Low camera, close. Mo's face is in the middle of the picture. No readable writing on the taxi. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, taxi yellow and brake-light red. Bold comic-book ink linework. Square card art, no text, no border.
```

## 036. The Landlord · Brawler

- At the end of your turn: DEBT 1.
- Flavour: "The hole in the wall is extra. It's a window now." (said by The Landlord)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A tall, thin man with a long chin, a pencil moustache, a fur-collared coat and a ring with a hundred keys, bending down to look through the front of a crooked apartment house as if it were a doll's house: he is as tall as its fourth floor. With two fingers he lifts the roof off and holds out his other hand for the rent, and the tenants on every floor, gangsters, a skeleton, a sailor, a robot, turn out their empty pockets. Wide, theatrical. His face is in the middle of the picture. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, old-money bottle green and brass-key gold. Bold comic-book ink linework. Square card art, no text, no border.
```

## 037. Tow-Truck Tina · Brawler

- When deployed: Put one enemy character in DEF position on top of its owner's deck.
- Flavour: "You can't park there." (said by Tina)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A broad, cheerful woman of about thirty-five with a red headscarf, tattooed arms, oily dungarees and a wrench behind her ear, leaning on the lever of an enormous rusty tow truck in the rain. The hook of its crane has caught a gigantic armoured knight who was crouching behind his shield by the belt, and he dangles helplessly over the street like a parked car, shield and all. An orange warning light turns on the roof. Low camera, looking up. Her face is in the middle of the picture, with the crane above. No readable writing on the truck. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, warning-light orange and headscarf red. Bold comic-book ink linework. Square card art, no text, no border.
```

## 038. Wrecking Ball Wanda · Heavy (1 sacrifice)

- This card has PIERCE.
- When deployed: Destroy up to 2 of your opponent's Hustle or Ambush cards, face-up or face-down.
- Flavour: "Mind your heads. Mind your house." (said by Wanda)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A muscular woman of about forty with a blonde plait, a dented hard hat with stars scratched into it, welding goggles and an orange work vest, riding standing up on a giant swinging wrecking ball as if it were a surfboard, one hand on the chain. She comes straight through the wall of a hideout: bricks, card tables, safes and three gangsters with their coffee cups still in their hands fly towards us. Dust in the light of the street behind her. Straight on, huge energy. Her laughing face is in the middle of the picture. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, safety orange and brick dust red. Bold comic-book ink linework. Square card art, no text, no border.
```

## 039. The Alley, Awake · Heavy (2 sacrifices)

- Your opponent must attack this card first if it is standing.
- When deployed: Switch all enemy characters to DEF position.
- At the start of your turn: RALLY 300.
- Flavour: "You fought in it. You bled in it. You never once said hello."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. The alley itself has stood up: a colossal, slow, ancient giant made of brick walls, bent fire escapes for ribs, a water tower for a shoulder, washing lines and cables for hair, hundreds of lit windows in the chest and two round streetlamps for eyes under a brow of broken neon signs. It leans protectively over a handful of tiny fighters standing in its open hand of cobblestones, while the enemy gang on the ground in front of it drops its weapons and looks up, and up. Rain runs off it like a waterfall. Seen from the street, looking up, vast. Its face with the two lamps is in the middle of the picture, with night sky above. The neon signs are only shapes, no letters. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, red and teal broken neon and a hundred warm yellow windows. Bold comic-book ink linework. Square card art, no text, no border.
```

## 040. Block Party · Hustle

- HEAL 300 for each character you control (up to 5).
- RALLY 300.
- Flavour: "Everyone's invited. Even Gary."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A whole street has shut itself off for a party in the middle of the night: strings of coloured bulbs from window to window, a long crooked table made from doors, a smoking barbecue in a shopping trolley, an old man dancing with a masked wrestler, and a grandmother feeding cake to a gangster with a bandaged head. Right in front, two sworn enemies with black eyes share one bottle of lemonade with two straws. Eye level, warm and full. The two faces in front are in the middle of the picture. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, coloured party bulbs in red, blue and yellow and barbecue glow. Bold comic-book ink linework. Square card art, no text, no border.
```

## 041. Garage Sale · Hustle

- Draw 3 cards, then discard 2 cards.
- Flavour: "One careful owner. Eleven careless ones."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. An open garage door in an alley at night with a mountain of junk pouring out of it: a stuffed bear, a stop light, a rocket, a pirate's chest, a gravestone, half a robot, a one-armed bandit, a bathtub. On top of the mountain a delighted young man with messy hair holds up one small, brightly shining thing he has just found, and throws two other things over his shoulder without looking. A bored woman in a dressing gown sits next to it all with a cash box. Eye level, crowded, funny. The young man's face is in the middle of the picture. No readable writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, treasure gold and garage-lamp green. Bold comic-book ink linework. Square card art, no text, no border.
```

## 042. Second Wind · Hustle

- One of your characters that already attacked this turn may attack again.
- Flavour: "He counted to nine. She was only listening."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A bruised, exhausted young woman fighter with short black hair and a torn vest, down on one knee in the middle of a rain-soaked street, has just lifted her head: her eyes blaze, and a storm of wind explodes outwards from her in a ring, blowing the rain, the hats, the bins and four startled thugs away. The puddle under her fist stands up in a perfect crown. Low camera, close, tremendous. Her face is in the middle of the picture, with rain and sky above. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, electric white wind and warm blood-orange backlight. Bold comic-book ink linework. Square card art, no text, no border.
```

## 043. Lost and Found · Hustle

- Return a card of your choice from your Gutter to your hand.
- Flavour: "One umbrella, one tooth, one cousin."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A dusty lost-property office in the cellar of a station: shelves up to the ceiling with labelled boxes, umbrellas, false teeth, a trombone, an anchor, a sleeping dog. Behind the counter a sleepy old man with a visor and half-moon glasses hands a whole, slightly crumpled gangster over to his overjoyed partner, with a paper tag tied to his ear and a box of his belongings in his arms. A single lamp hangs over the counter. Eye level, dry humour. The returned man's face is in the middle of the picture, with shelves above. The labels are only scribbles, nothing readable. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, paper-tag cream and office-lamp green. Bold comic-book ink linework. Square card art, no text, no border.
```

## 044. Steel-Toe Boots · Hustle (Equip)

- The equipped character gains +300 ATK.
- The equipped character has PIERCE.
- Flavour: "Size nine. Fits any door."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A pair of enormous, scuffed black work boots with shining bare-steel toecaps, one of them just coming straight through a heavy wooden door towards us: splinters, hinges and the door handle hang in the air around the steel, which mirrors a tiny surprised guard with a sandwich. Extreme low camera, the boot huge in the foreground, warm street light behind it. The steel toecap with the reflected face is in the middle of the picture. No people except the reflection, no writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, polished steel silver and splintered-wood amber. Bold comic-book ink linework. Square card art, no text, no border.
```

## 045. Road Works · Hustle (Continuous)

- Once per turn, when your opponent deploys a character: Switch that character to DEF position.
- Flavour: "Expected completion: yes."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A street completely blocked by roadworks that have clearly been there for years: striped barriers with moss on them, a forest of orange cones, a deep hole with a ladder, blinking lamps, and three workers in orange vests drinking tea and looking into the hole. In front of it a whole gang on motorbikes, in armour and with flaming chains, has had to stop and waits in a tidy queue, the leader drumming his fingers. A traffic light on a stand shows red. Eye level, deadpan. The gang leader's face is in the middle of the picture. No readable signs. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, traffic-cone orange and stop-light red. Bold comic-book ink linework. Square card art, no text, no border.
```

## 046. Trash Can Lid · Ambush

- When an enemy attacks one of your characters: The attacked character gains SHIELD.
- Flavour: "Dent number four hundred and six."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A small, fierce teenager in a too-big coat holds up a round, battered dustbin lid with both hands like a knight's shield, and a colossal iron-ringed fist has just hit it: a ring of sparks and a visible shock wave of sound burst from the metal, and the owner of the fist is trembling all over from the blow like a bell. The kid looks out from under the edge of the lid with one eye, very surprised that it worked. Low camera, close. The eye and the lid are in the middle of the picture, with the giant above. No writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, spark yellow and dented-metal silver. Bold comic-book ink linework. Square card art, no text, no border.
```

## 047. Banana Peel · Ambush

- When an enemy attacks one of your characters: Switch the attacker to DEF position and negate the attack.
- Flavour: "Forty years of training. One piece of fruit."

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A mighty masked warrior in full armour with a sword as long as a car hangs flat in the air above a wet alley, both feet higher than his head, his mouth a perfect round O, because of one single yellow banana peel that is still sliding along the ground. Everything has come off him: helmet, sword, one boot, a photograph of his mother. On a bin beside him a small monkey in a bow tie eats the banana and watches. Eye level, frozen in time, very funny. The warrior's face is in the middle of the picture. No writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, banana yellow and comic impact red. Bold comic-book ink linework. Square card art, no text, no border.
```

## 048. Car Alarm · Ambush

- When an enemy attacks one of your characters: Your Downed characters stand back up.
- When an enemy attacks one of your characters: The attacker loses 300 ATK for this Brawl.
- Flavour: "WEE-OO WEE-OO WEE-OO WEE-OO"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. A gangster in the middle of an attack has just knocked his elbow against an old parked car, and the whole night explodes: the headlights flash like lightning, rings of sound burst from the bonnet, every window in the houses above lights up at once, and all over the street knocked-out fighters sit bolt upright with their hair on end. The gangster stands in the middle of it, shoulders up to his ears, a finger on his lips. Slightly from above, comic panic. His face is in the middle of the picture. No letters, no written sounds. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, flashing headlight white and indicator orange. Bold comic-book ink linework. Square card art, no text, no border.
```

## 049. Open Manhole · Ambush

- When an enemy attacks one of your characters: Return the attacker to its owner's hand.
- Flavour: "Watch your st—"

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. Seen from below, out of the dark: a round open manhole with bright neon night sky behind it, and through the opening falls a huge furious brute straight towards us, arms and legs spread wide, coat flying, his hat still hanging in the air where he was. At the edge above, two street kids look down and one of them is already pushing the iron lid back with his foot. Wet brick, a ladder he has just missed, two curious rat eyes. Extreme low camera, dizzy. The falling man's face is in the middle of the picture. No writing. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, neon-sky magenta and sewer green. Bold comic-book ink linework. Square card art, no text, no border.
```

## 050. Noise Complaint · Ambush

- When an enemy attacks one of your characters: SILENCE all enemy characters until the end of this turn.
- Flavour: "It is THREE in the MORNING." (said by Everyone)

```
Using the same art style as the reference image. Take only the art style: don't reuse the reference's character, pose, clothes or props. In the middle of the loudest street fight of all time everybody has suddenly frozen and gone silent, mouths open, fists in the air, a flaming bottle still in somebody's hand, because one very small, very angry old lady in a nightgown, hairnet and slippers stands between them with one finger on her lips. The shockwave of her "shh" has blown out every flame and every neon sign in the street. In the windows above, the neighbours nod. Eye level, wide, funny. The old lady's face is in the middle of the picture. No writing, no written sounds. Colour scheme: charcoal and steel grey, grimy brick and warm sodium-orange streetlight, soft nightgown lilac and one white bedroom lamp. Bold comic-book ink linework. Square card art, no text, no border.
```
