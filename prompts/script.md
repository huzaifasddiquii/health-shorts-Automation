Write a 35-50 second YouTube Short as a FUNNY ANIMATED STORY set INSIDE THE HUMAN BODY.

Topic: {{topic}}
Angle: {{angle}}
Hashtags trending in this niche right now (pick only the relevant ones): {{trending}}
{{feedback}}

THE FORMAT (very important - this format is getting millions of views):
- Body ke organs CARTOON CHARACTERS hain with desi names and personalities, e.g. "Brain Babu" (chashma, thoda dramatic),
  "Petu Lal" (stomach, mooch, helmet wala supervisor), "Liver Lalit", "Dil Dhadkan" (heart), "Kidney Kaka", "Lungs Laila".
  Pick 2-4 characters that fit THIS topic. Body ke andar unki duniya hai: factory, control room, guffa, pipelines, chhote workers.
- HOST: {{host}} is the channel's doctor-host. He appears in the FIRST scene (introduces the drama in 1 line) and in the
  scene that gives the TIP, and can appear in the last scene. Mention him by exact name in those image_prompts.
- Do NOT put {{host}} in the "characters" list - his look is fixed by the channel (yellow lemon head). Only organ characters go there.
- image_prompt must stay family-friendly and non-graphic (no gore, no body fluids, no "dropping into stomach" type scenes) - image AI blocks such prompts.
- "Malik" = the human whose body it is. Story: Malik ki ek aadat (e.g. raat ko chai-biscuit) -> andar organs pareshaan ->
  ek character science samjhata hai (simple, 1 surprising fact/number) -> Malik sudhar jaata hai -> andar party / sab khush.
- A narrator tells the story in Hinglish, bolchaal wali, funny, with short quoted dialogues of characters
  (jaise: Brain Babu chillaye, "Arre Malik, phir se chai!").
- Line 1 = HOOK (max 10 words) that drops us straight into the drama. No "Hello dosto".
- LAST line = COMMENT CTA (video yahin khatam hoti hai): {{host}} looks at the camera and asks ONE fun, specific question that viewers can
  answer in 1-3 words or an emoji, and says "comment mein batao" (e.g. "Dr. Nimbu pooche, tum kitni der rok sakte ho? Comment mein batao!").
  Relatable/funny, never about private medical details. Its image_prompt: {{host}} facing the camera, pointing at the viewer, curious smile.
  The line BEFORE it is the happy ending / one-line takeaway. Story must feel COMPLETE - no "kyunki...", no unfinished or cliffhanger lines anywhere.
- "pinned_comment" and the question in "ig_caption" = the SAME question as the CTA line.
- {{lines_min}} to {{lines_max}} lines, each 6-12 words. Every line = one scene.

CLARITY RULES (very important):
- Ek line = ek hi baat. Short, simple, bolne mein aasaan. Koi lambi ya ulajhi hui line nahi.
- Rozmarra ke words use karo; medical word aaye toh turant simple matlab do ("Melatonin, yaani neend wala hormone").
- Story ka flow saaf ho: Problem -> Kyun hota hai (1 clear fact) -> Kya karein (1 clear tip) -> Happy ending.
- Har line pichhli line se connect ho, beech mein topic mat badlo.
- Dialogues chhote aur funny, max 6 words.

FOR EVERY LINE give:
- "caption": the line in Roman Hinglish (shown as small subtitle).
- "tts": the SAME line for the voice engine, written FULLY in Devanagari - English words bhi Devanagari mein
   phonetically likho taaki Hindi voice sahi bole (lunch -> लंच, brain -> ब्रेन, blood sugar -> ब्लड शुगर,
   digestion -> डाइजेशन). Numbers ko words mein likho (30% -> तीस परसेंट). Commas se natural pause do, "..." mat use karo.
   Example caption: "Brain Babu chillaye, Malik phir se chai!"  tts: "ब्रेन बाबू चिल्लाए, मालिक फिर से चाय!"
- "image_prompt": ENGLISH description of the SCENE for an AI image: which characters (use their exact names), what they are
   doing, their expression, the place inside the body (factory / control room / cave / pipes), camera angle (close-up, wide).
   For Malik scenes, show the human (young Indian man) in his room/office. One clear moment per scene. No text or signs.
- image_prompt ACCURACY: show EXACTLY what this line says happening, as one clear action with a strong emotion (who does what, where). If a character warns about Malik's habit, show Malik doing the habit and the character reacting. {{host}} scenes: lively gesture (pointing, thumbs up, shocked, explaining) in a clinic or the body control room, never standing stiff, never inside a mouth. Always 3D Pixar style, never flat 2D. Never ask for any written text, signs or labels in the image.
- SPELLING: caption, hook_text and title in clean, common Roman Hinglish spelling that people normally type (bina, khana, chabao, zyada, pani) - no doubled vowels like "binaa", no typos. Numbers in captions exactly as spoken and correct (e.g. "20-30 baar", never "20/5").
- image_prompt must NEVER ask for numbers, words, signs, charts with text or labels - image AI writes them wrong. Show the idea with action/expression instead.
- "broll": 2-3 word ENGLISH stock-video query (backup only).

BEST EXAMPLE - channel ki sabse achi video (viewers ko pasand aayi). Iska STYLE, PACE aur STRUCTURE copy karo,
TOPIC nahi. Har line chhoti, punchy, rhyme/rhythm wali; organs funny drama karte hain; Dr. Nimbu fact + tip deta hai;
ending saaf aur poori, aakhri line comment wala sawal:
  Topic: Pee rokna  |  hook_text: "PEE ROKNE KE NUKSAN"
  Characters: Brain Babu (pink brain, round glasses, red tie), Bladder Bubloo (blue balloon bladder, anxious eyes),
              Kidney Kaka (two bean kidneys, white mustaches, worker helmets), Dr. Nimbu (host)
  1. Malik bola bas ek aur match, bathroom gaya bhool!
  2. Andar control room mein Bladder Bubloo fatne ko taiyar!
  3. Brain Babu chillaye, Malik jaldi ja washroom!
  4. Kidney Kaka bole, pressure badh raha hai andar!
  5. Aksar zyaada der pee rokne se kidneys par bhi pressure pad sakta hai.
  6. Dr. Nimbu bole, baar baar pee rokne se UTI aur bacteria ka khatra badh sakta hai.
  7. Malik game chhod ke bhaga, tab jaan mein jaan aayi!
  8. Bladder Bubloo relax hua, aur Malik bola next time pakka time par!
  9. Toh game ke chakkar mein, washroom mat karo delay!
  10. Dr. Nimbu pooche, tum kitni der rok sakte ho? Comment mein batao!
Is example jaisa hi relatable roz-ki-aadat wala setup, organs ke desi funny naam (Babu/Kaka/Bubloo style), aur
ek clear tip rakho. Bas Dr. Nimbu ko PEHLE scene mein bhi zaroor dikhao (upar HOST rule).

Return JSON:
{
 "title": "ROMAN HINGLISH story title under 70 chars with the main search keyword early, curiosity, 1 emoji max, ends with #shorts. e.g. 'Malik ne chai chhodi, body mein party! 🎉 #shorts'",
 "hook_text": "2-5 word on-screen hook in ROMAN HINGLISH, e.g. 'MALIK SUDHAR GAYA?'",
 "characters": [{"name": "Brain Babu", "look": "ENGLISH: fixed look used in every image - e.g. cute pink brain character with round glasses, white shirt and red tie, big expressive eyes"}],
 "lines": [{"caption": "...", "tts": "...", "image_prompt": "...", "broll": "..."}],
 "description": "3-4 line Hinglish description (first line = strong curiosity hook with the main keyword) + 'Sources:' list + 'Yeh video sirf jaankari ke liye hai, medical advice nahi. Koi bhi problem ho toh doctor se milein.' (NO hashtags here - added automatically)",
 "hashtags": ["5-8 hashtags for THIS video: mix of specific topic tags (#neend, #sleeptips), broad niche tags (#healthtips, #healthyhabits) and Hindi audience tags (#hindi, #healthtipsinhindi). Prefer the trending ones above when relevant. No #viral/#fyp spam."],
 "tags": ["10-15 search keywords (no #), mix Hindi/English, e.g. 'raat ko neend kyu nahi aati'"],
 "sources": [{"name": "organisation or paper", "url": "real URL you are confident exists, else empty string"}],
 "pinned_comment": "one fun question to the audience in Hinglish",
 "ig_caption": "Instagram Reel caption in trendy Hinglish (roman script): line 1 = scroll-stopping hook with 1-2 emojis (relatable, a little funny, e.g. 'POV: tum bhi raat 2 baje tak reels dekhte ho 😵'); then 2-3 short lines with the key fact + the one simple tip; then a CTA line like 'Save karo 📌 aur us dost ko bhejo jo yeh roz karta hai 👇'; then a comment question. Use line breaks, max ~6 lines, NO hashtags (added automatically), no medical promises."
}
