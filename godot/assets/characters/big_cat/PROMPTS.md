# The Big Cat texture prompts

All five source images were generated with the built-in OpenAI image model via ChatGPT on November 28, 2026 (Pacific time). Each call supplied the same private owner photo as a visual reference. The photo is excluded from the repository.

## `generated/fur.png`

> Use the reference photo only to identify the cat's coat. Create a photoreal 1:1 seamless PBR albedo texture swatch of its long cream-white and lightly silver beige body fur. Running downward, flowing fine hairs and soft small clumps. Opaque edge-to-edge swatch of fur only, evenly lit, no highlights, shadows, face, limbs or objects.

## `generated/fur_matted.png`

> Use the reference cat's cream long fur as the base. Make a seamless opaque square flat PBR albedo swatch of weathered zombie cat fur, with matted downward clumps, dried maroon blood near the edges of clumps and one small healed scar. Keep roughly 85% cream and smoke-beige coat and visible fine strands. Uniform diffuse lighting, no shadows, geometry, animal parts, or text.

## `generated/face.png`

> Use the reference photo to match this cat's silver-grey lynx point markings. Make a square game texture for frontal planar projection on a sculpted 3D cat head. Straight-on symmetrical orthographic diffuse albedo, face fills frame edge to edge, fur only: dark brown-grey tabby M on the forehead and sweeping dark cheek stripes, caramel bridge and pale muzzle fur. The underlying fur continues through eye sockets and over the nose position because eyes and nose are separate meshes. No visible eyeballs, nose leather, mouth, ears, whiskers, background, cast shadows or text. Top is forehead, bottom is pale jaw, tan bridge centered in lower middle.

## `generated/eye.png`

> Using the cat photo as the color reference, make a square albedo map for one glowing icy-blue feline iris with a dark vertical slit pupil. One centered iris viewed straight on, diameter exactly the width of the canvas, crisp radial fibers, deep slate blue outer limbal ring, uniform white-free iris, no sclera, eyelids, reflections, specular lighting, text, or other content.

## `generated/details.png`

> Use the supplied private cat photo as a visual reference only for feline coloring and fur texture. Create a square game texture source sheet divided into four exact equal square quadrants, with no gutter, text, markings, labels, props, cat silhouette or background scene. Each quadrant is an independent flat orthographic material swatch, evenly lit, filling its square all the way to its edges. Top left: dusty warm rose-brown cat nose leather, fine pores, even natural coloration. Top right: gray-beige feline inner-ear skin covered in fine pale peach and cream hairs, hairs running upward. Bottom left: dark muted burgundy cat mouth and gum tissue with fine wet mottling, no teeth or objects. Bottom right: a single pale ivory loose long-hair cat fur tuft with thin strands spreading upward from a centered broad dense base, isolated against perfectly pure black, with margins on both sides and at the top, filling most of its quadrant vertically. Fur color matches the bright cream ruff in the reference. Photoreal materials. These are swatches for UV mapping a 3D cat, not a depiction or reproduction of the photo.

## Post-processing

Run `python3 tools/prepare_big_cat_textures.py` with Pillow and NumPy. It offsets and blends the two body fur swatches for tiling, derives darker point fur from the clean swatch, and packs both body variants, face fur, and cropped detail swatches into the 2048 × 1024 albedo atlas. Texel gutters protect the seams at lower mips. The matching OpenGL normal atlas comes from local luminance gradients with broad color changes removed from the fur height proxy. The generated fur clump is resized to 512 × 512 and keyed to alpha. The iris is resized to 256 × 256. Blender embeds the four prepared maps in the GLB.
