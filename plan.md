# College slam book — website plan

## Goal

Build a creative, personal slam book for a final-year undergraduate at IIIT-Delhi. Friends should be able to visit a hosted website, fill in the questionnaire, upload a picture, and submit their memories. Ultimately, only the owner should be able to view responses. Hosting, storage, authentication, and their costs and limits will be decided later; do not pretend that a frontend-only solution makes responses private.

This document is a creative and implementation brief. Build the experience in a way that can be revised as the owner supplies more personal details and references.

## Creative direction

- **Theme:** a nostalgic college yearbook crossed with a signed white shirt from the last days of college. It should feel cutesy, warm, playful, and personal, with a boyish character as understood by the owner—not a generic corporate form or a rigid stereotype.
- **Visual motifs:** pen doodles, handwritten signatures, shirt-pocket details, marker scribbles, little stars, arrows, underlines, taped notes, photo frames, and yearbook annotations. Use these with restraint so that the answers remain easy to read.
- **Palette:** choose colours that suit the theme. Use a vibrant mix of electric blue, punchy pink, sunny yellow, lime green and orange, with dark ink for contrast. Give chapters their own playful colour combinations.
- **Typography:** combine a readable text face with a distinctive handwritten or yearbook-inspired display face. Handwriting is for accents and headings, never at the expense of legibility.
- **Composition:** make it feel like one lovingly assembled artifact, with varied section treatments and small surprises, while preserving a clear reading order. A subtle white-shirt illustration or fabric-inspired area could invite friends to leave their mark; it should not distract from the form.
- **Motion:** use lively, playful motion: floating stickers, a moving ticker, bouncy hover interactions, and subtle animated doodles. Respect reduced-motion preferences and keep the page pleasant without animation.
- **Originality:** create a cohesive design with personality rather than assembling generic form cards. Avoid relying on copyrighted college logos or images unless the owner supplies or authorizes them.

## Personal details to fill in later

Keep these in a single easy-to-edit configuration or content file, with tasteful temporary copy until the owner provides the final words:

- Owner's name and the slam book's title.
- Welcome message and closing/thank-you message.
- IIIT-Delhi references, campus details, inside jokes, graduation year, and any approved imagery.
- Any future visual references or changes to the colour palette.

Do not invent personal stories, inside jokes, or specific campus experiences and present them as real.

## Experience and page structure

Create **one long scrolling page**, not a wizard or one-question-at-a-time flow. Group questions into friendly themed sections with visible headings. Suggested flow:

1. **Cover / welcome:** yearbook-inspired title, short personal welcome, and a clear invitation to fill it in. Include a small visual nod to a signed white shirt.
2. **Meet you:** identity, contact, and picture.
3. **Your favourites and little things:** favourites, personality, hobbies, happiness, and something unexpected.
4. **The college chapter:** days, places, songs, and films associated with college.
5. **Then and next:** advice to their first-year self and their five-year outlook.
6. **Most likely to:** the seven playful superlatives, each with its own answer field.
7. **You and me:** the personal questions about the owner, shared memories, and a photograph with its own upload.
8. **Finish:** submit control and a warm closing note; display a clear success state only when a real submission succeeds.

Section names and decorative microcopy may be refined, but preserve the meaning and wording of the questions below unless the owner asks otherwise. Make the form welcoming on mobile as well as desktop. Allow people to revisit earlier answers by scrolling; do not split the experience into separate screens.

## Questionnaire

Render each item as its own labelled input. Choose short text inputs for names, handles and short answers; a date input for birthday; a file input for the picture; and textareas for answers that may need more room. For birthday, confirm later whether the year is needed before making it mandatory. Add a separate image upload with preview and removal for the final photograph question as well as the first image upload. Give both the three-word description and the three happy things three separately labelled fields.

### Meet you

1. What's your full name?
2. What's a nickname that has stuck with you?
3. When is your birthday?
4. Your Instagram handle?
5. Upload a picture that you think represents you or your college life.

### Your favourites and little things

6. Fav song.
7. Fav movie.
8. Fav snack.
9. Describe yourself in three words.
10. List your hobbies.
11. 3 things that make you happy.
12. What's something about you that most people in this circle probably don't know?

### The college chapter

13. If you could relive one particular day from college, which would it be?
14. What's your favourite place on campus, and why?
15. Your college life as a song?
16. Your college life as a movie?

### Then and next

17. If you could go back and meet your first-year self, what would you tell them?
18. Where do you see yourself in the next 5 years?

### Who is:

19. Most likely to become ridiculously successful
20. Most likely to disappear and return after six months like nothing happened
21. Most likely to get married first
22. Most likely to still be partying at 50 (or equivalent chaos)
23. Most likely to become a politician
24. Most likely to become everyone's therapist
25. Most likely to organise the next reunion

### You and me

26. What place do I hold in your life, and how would you describe the role I've played in it?
27. What's a memory involving me that you'll never forget?
28. If you could preserve one photograph of us from these years, which would it be?

## Form behaviour and accessibility

- Give every control a visible label, sensible input type, keyboard support, visible focus, and accessible error messages. Maintain readable contrast and usable touch targets.
- Decide which answers are required with the owner later; do not silently make every question mandatory. Clearly mark the final choices. Avoid imposing an exact three-word limit unless requested.
- Provide image selection and a preview with an option to replace or remove it. Agree on accepted formats and size limits when the storage solution is chosen; validate on the server as well as the client.
- Preserve entered answers through ordinary interactions and validation errors. If draft persistence is considered, explicitly account for privacy on shared devices and decide with the owner.
- Show an honest loading, error, and success state. Never discard answers on a failed submission. Do not claim a response has been saved when no backend exists.
- Keep layout responsive and usable with reduced motion, zoom, and keyboard navigation.

## Architecture and deferred decisions

- Separate questionnaire content, presentation, form state, and a submission interface so a real backend can be connected later without redesigning the page.
- For the initial visual prototype, use an explicitly labelled local/demo submission state, or leave submission unavailable with a clear explanation. Do not imply that a demo is hosted, saved, or private.
- Later, compare hosting and backend options with the owner against budget, expected number of responses, image storage and upload limits, setup effort, reliability, and maintenance.
- Before accepting real responses, implement server-side persistence and validation, secure image storage, authenticated owner-only access to responses and images, and appropriate access rules. Client-side hiding, a secret URL, or a password embedded in frontend code is not sufficient. Decide how responses can be exported and deleted, and communicate the intended use of answers and images to respondents.
- Choose the specific framework and services once the implementation environment and constraints are known. Prefer a maintainable, lightweight solution suitable for static hosting plus a backend if the eventual service supports it.

## Suggested build sequence

1. Confirm the remaining personal content and any design preferences; keep placeholders editable in the meantime.
2. Establish the visual system and build the responsive long-scroll page with all 28 questions and image preview.
3. Review the design and wording with the owner; iterate on the yearbook and signed-shirt details.
4. Explore hosting, persistence, image handling, owner authentication, cost, and privacy with the owner; implement the selected approach.
5. Test the full submission and owner-only viewing flow, including errors, image limits, mobile, keyboard navigation, and unauthorized access, before sharing the live link.

## Acceptance criteria

- The design reads as a personal, playful college yearbook with signed white-shirt touches and works across screen sizes.
- The page contains all 28 questions above, in the intended thematic order, with two independent image uploads and suitable answer controls, including three individual inputs for each three-item answer.
- All personal details are easy to update without rewriting the form.
- Submission states accurately reflect whether responses can actually be saved.
- Before launch, real responses and uploaded images are accessible only to the authenticated owner, and the complete flow has been tested.


## Visual revision: dark, interactive campus scrapbook

- Use a near-black canvas with vibrant, contrasting chapter accents, colourful paper, and legible ink. Keep input text and focus indicators clear.
- Fill each chapter with playful college objects: stationery, laptops, graduation caps, offer letters, coffee, ID cards, notebooks and other doodles. Objects react to hover and keyboard focus; provide reduced-motion support.
- Include clearly marked, editable IIIT-Delhi reference placeholders on the decorative objects. Replace them only with details supplied by the owner.
- Make the cover photograph's heart interactive and fix the signed-shirt lettering so it fits inside the illustration.
- Ask the final shared photograph question once, with its own upload and preview.
