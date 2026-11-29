# Pending Big Cat texture requests

These details should be **generated with ChatGPT**, as required by the owner.
They are intentionally not painted procedurally in this pass. The current GLB
uses recoloured ChatGPT skin/mouth swatches and modelled wound/rib geometry as
placeholders. Generate each image at 1024 × 1024 or higher, save the original
under `generated/`, then composite it into the atlas in
`tools/prepare_big_cat_textures.py`.

## `generated/mangy_skin.png`

Use on the bald flank and leg patches in place of the recoloured inner-ear
swatch. The intended base colour is grey, not healthy pink.

> Create an original seamless square PBR albedo texture of necrotic hairless feline skin for a gritty undead boss in a realistic horror shooter. Ash-grey and cold desaturated taupe skin, thin wrinkled texture, irregular healed scar ridges, several old dark scratches, sparse ingrown hair follicles and tiny cracked scabs. Mostly intact grey skin with localized bruised plum-grey staining; no gore pool and no bright healthy pink. Photoreal fine detail with even diffuse illumination, flat orthographic swatch, no directional shadows, no animal silhouette, no body parts, no fur clumps, no objects, no text, no logo, no border. The pattern should repeat without an obvious central feature.

## `generated/rib_wound.png`

Use as the albedo inside the existing right-flank wound. Keep the existing
modelled ragged skin rim and bone arcs for silhouette/parallax; this image
should supply convincing tissue between them.

> Create an original square game albedo texture for the inside of a large open wound on an undead long-haired cat's flank, viewed straight on in orthographic projection. Deep oxblood and near-black maroon exposed muscle with wet fibrous strands, torn darker fascia, subtle yellowed fat at a few torn edges, and portions of four curved old ivory feline ribs crossing vertically with anatomical separation. Grimy dried blood at the perimeter and restrained wet highlights only on the tissue. Center the wound bed, darken it toward the cavity, and fade to transparent alpha at the irregular outer edge so an existing geometry rim can surround it. Photoreal Black Ops Zombies-style readable gore, not a neat medical diagram and not a decorative oval. No whole animal, no fur silhouette, no background, no text, no logo, no props, no cast shadow. Flat albedo/alpha only.

## `generated/coagulated_fur.png`

Optional upgrade for the chin, bib and paw cards if the later render still
reads as flat red tint rather than blood trapped between hairs.

> Create an original seamless square PBR albedo swatch of long cream-white feline fur soaked and clumped by mostly dried blood. Keep about half of the individual dirty cream and smoke-grey strands readable, while irregular coagulated dark burgundy blood binds locks into jagged heavy clumps. A few fresher wet maroon creases, no bright arterial red, no skin surface, no wound, no animal silhouette. Photoreal hair-level detail, strands flowing downward, flat orthographic material swatch with even diffuse lighting, no cast shadows, no objects, no text, no logo, no border. Suitable for repeating on fur geometry and for tinting existing alpha fur cards.
