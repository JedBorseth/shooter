//! Team colours and character materials.
//!
//! Every character kit (the soldier, the first-person arms, the zombies) is
//! one mesh with one baked texture atlas (`tools/build_character_assets.py`).
//! Each vertex carries a palette role (`uniform`, `vest`, `accent`, ...). Cloth
//! and gear roles are *tinted*: the atlas holds only their shading detail and
//! each team maps the role to a colour. Skin, eyes, lenses, and hardware keep
//! the atlas colour.
//!
//! The two teams differ in value first (light tan and coyote against dark
//! charcoal and black), so they read apart in silhouette and for colour-blind
//! players, and in accent hue second (blue against red-orange), on the helmet
//! band and armbands. See `docs/art-direction.md`.

use std::cell::RefCell;
use std::collections::HashMap;

use godot::classes::{Shader, ShaderMaterial, Texture2D};
use godot::prelude::*;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Team {
    /// The local player's side: tan and coyote, blue accents.
    Allies,
    /// The other side: charcoal and black, red-orange accents.
    Enemies,
    /// The undead in Zombies: sickly skin, filthy civilian clothes, blood.
    Zombies,
}

impl Team {
    pub fn from_index(index: i32) -> Self {
        match index {
            0 => Team::Allies,
            2 => Team::Zombies,
            _ => Team::Enemies,
        }
    }
}

/// Every role, in the order the build tool numbers them (at most 16).
pub const ROLES: [&str; 13] = [
    "skin", "uniform", "gloves", "pants", "boots", "mask", "helmet", "visor", "vest", "webbing",
    "accent", "eyes", "metal",
];

/// Roles whose albedo is shading detail, coloured per team.
const TINTED: [&str; 9] = [
    "uniform", "gloves", "pants", "boots", "mask", "helmet", "vest", "webbing", "accent",
];

/// A character mesh and its texture atlas. The model's material is named
/// `character_<kit>`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum Kit {
    Soldier,
    Arms,
    /// One of the zombie bodies (0 to 4: `zombie`, `zombie_b`, ...). Zombie
    /// kits keep their clothes' own colours: no role is tinted.
    Zombie(u8),
}

/// The zombie kits' directories, in `Kit::Zombie` order.
const ZOMBIE_KITS: [&str; 5] = ["zombie", "zombie_b", "zombie_c", "zombie_d", "zombie_e"];

impl Kit {
    pub fn from_material_name(name: &str) -> Option<Self> {
        match name {
            // Models built before the atlas used a single `character` material.
            "character" | "character_soldier" => Some(Kit::Soldier),
            "character_arms" => Some(Kit::Arms),
            _ => {
                let dir = name.strip_prefix("character_")?;
                let i = ZOMBIE_KITS.iter().position(|k| *k == dir)?;
                Some(Kit::Zombie(i as u8))
            }
        }
    }

    fn dir(self) -> &'static str {
        match self {
            Kit::Soldier => "soldier",
            Kit::Arms => "arms",
            Kit::Zombie(i) => ZOMBIE_KITS[usize::from(i).min(ZOMBIE_KITS.len() - 1)],
        }
    }
}

#[cfg(test)]
fn role_index(role: &str) -> Option<usize> {
    ROLES.iter().position(|r| *r == role)
}

/// A team's colour for a role (linear values are what the shader multiplies
/// the detail by; these are sRGB).
pub fn colour(team: Team, role: &str) -> Color {
    let rgb = |r, g, b| Color::from_rgb(r, g, b);
    match (team, role) {
        // Civilian clothes, filthy and faded: the zombie atlas carries their
        // own colours in its detail, so these stay near neutral.
        (Team::Zombies, "uniform") => rgb(0.5, 0.48, 0.44),
        (Team::Zombies, "pants") => rgb(0.42, 0.42, 0.42),
        (Team::Zombies, "boots") => rgb(0.36, 0.33, 0.3),
        (Team::Zombies, "gloves" | "mask") => rgb(0.45, 0.43, 0.4),
        (Team::Zombies, "vest" | "webbing" | "helmet") => rgb(0.3, 0.29, 0.25),
        (Team::Zombies, "accent") => rgb(0.36, 0.03, 0.02),
        // Allies: tan combat shirt and trousers, a darker coyote carrier and
        // ranger-green webbing, so the kit reads apart from the shirt.
        (Team::Allies, "uniform") => rgb(0.6, 0.53, 0.4),
        (Team::Allies, "pants") => rgb(0.5, 0.45, 0.34),
        (Team::Allies, "gloves") => rgb(0.24, 0.21, 0.17),
        (Team::Allies, "boots") => rgb(0.46, 0.38, 0.28),
        (Team::Allies, "mask") => rgb(0.5, 0.46, 0.36),
        (Team::Allies, "helmet") => rgb(0.52, 0.46, 0.34),
        (Team::Allies, "vest") => rgb(0.43, 0.375, 0.27),
        (Team::Allies, "webbing") => rgb(0.34, 0.355, 0.265),
        (Team::Allies, "accent") => rgb(0.16, 0.56, 1.0),
        // Enemies: charcoal shirt and trousers, near-black kit, and a lighter
        // helmet so the head reads apart from the body.
        (Team::Enemies, "uniform") => rgb(0.255, 0.265, 0.275),
        (Team::Enemies, "pants") => rgb(0.215, 0.225, 0.235),
        (Team::Enemies, "gloves") => rgb(0.17, 0.17, 0.17),
        (Team::Enemies, "boots") => rgb(0.165, 0.155, 0.145),
        (Team::Enemies, "mask") => rgb(0.2, 0.2, 0.21),
        (Team::Enemies, "helmet") => rgb(0.225, 0.235, 0.225),
        (Team::Enemies, "vest") => rgb(0.175, 0.18, 0.185),
        (Team::Enemies, "webbing") => rgb(0.19, 0.195, 0.2),
        (Team::Enemies, "accent") => rgb(1.0, 0.24, 0.1),
        // Untinted roles keep the atlas colour.
        _ => rgb(1.0, 1.0, 1.0),
    }
}

/// Kit zombies have lost: the helmet, eye protection, face covering, belt,
/// and pads, so they read as bodies, not soldiers (and a horde draws far
/// fewer triangles). Their eyes glow instead (`SoldierRig` adds them). No
/// zombie body has a plate carrier; the `vest` role on a zombie is a plant
/// worker's hi-vis vest (`tools/blender_rags.py`), drawn.
fn hidden(team: Team, role: &str) -> bool {
    team == Team::Zombies
        && matches!(
            role,
            "helmet" | "visor" | "mask" | "webbing" | "metal" | "accent"
        )
}

/// Part groups the soldier kit swaps per character (`tools/blender_gear.py`):
/// two face coverings, and the skin each one replaces.
const BALACLAVA: i32 = 1 << 1;
const GAITER: i32 = 1 << 2;
const LOWER_FACE: i32 = 1 << 3;
const UPPER_HEAD: i32 = 1 << 4;

/// The zombies' modelled gore (`tools/blender_gore.py`): pairs of part
/// groups, the intact piece and the gore that replaces it. Each zombie draws
/// one of each pair (the jaw: intact, torn off, or hanging off one hinge).
const RIBS_OPEN: i32 = 1 << 5;
const RIBS_CLOSED: i32 = 1 << 6;
const JAW_ON: i32 = 1 << 7;
const JAW_OFF: i32 = 1 << 8;
const ARM_ON: i32 = 1 << 9;
const ARM_OFF: i32 = 1 << 10;
const JAW_HANGING: i32 = 1 << 11;
const SHOULDER_ON: i32 = 1 << 12;
const SHOULDER_OFF: i32 = 1 << 13;
const SCALP_ON: i32 = 1 << 14;
const SCALP_OFF: i32 = 1 << 15;

/// Which of its body's gore a zombie wears, as the part groups it does not
/// draw: the chest or belly torn open (one in three), the lower jaw torn off
/// or hanging off one hinge (one in five), a forearm gone at the elbow (one
/// in six), a shoulder bitten open to the collarbone (one in four), the
/// scalp torn off the skull (one in four), never more than two at once, so
/// most of a horde is whole enough to read as people and the worst stand
/// out, as Black Ops' gibbed zombies do, and no two bodies wear the same
/// wound.
pub fn zombie_gore(seed: u64) -> i32 {
    let mut x = seed ^ 0x6A09_E667_F3BC_C908;
    let mut roll = || {
        x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        x ^= x >> 31;
        (x % 1000) as f32 / 1000.0
    };
    // Chest, jaw, arm, shoulder, scalp.
    let odds = [0.33, 0.2, 0.17, 0.25, 0.25];
    let mut worn = odds.map(|p| roll() < p);
    while worn.iter().filter(|&&w| w).count() > 2 {
        // Keep two, dropped by the seed.
        let on: Vec<usize> = (0..worn.len()).filter(|&i| worn[i]).collect();
        worn[on[(roll() * on.len() as f32) as usize % on.len()]] = false;
    }
    let hanging = roll() < 0.5;
    let [chest, jaw, arm, shoulder, scalp] = worn;
    (if chest { RIBS_CLOSED } else { RIBS_OPEN })
        | match (jaw, hanging) {
            (false, _) => JAW_OFF | JAW_HANGING,
            (true, false) => JAW_ON | JAW_HANGING,
            (true, true) => JAW_ON | JAW_OFF,
        }
        | (if arm { ARM_ON } else { ARM_OFF })
        | (if shoulder { SHOULDER_ON } else { SHOULDER_OFF })
        | (if scalp { SCALP_ON } else { SCALP_OFF })
}

/// Which part groups a character does not wear, from a per-character seed: a
/// balaclava, a neck gaiter over the nose, or a bare face, so a squad is not
/// a row of clones. A covering hides the skin it covers.
pub fn hidden_parts(seed: u64, team: Team) -> i32 {
    if team == Team::Zombies {
        // Bare heads: no coverings, every bit of skin shown; and its gore.
        return BALACLAVA | GAITER | zombie_gore(seed);
    }
    match seed % 3 {
        0 => BALACLAVA | LOWER_FACE,
        1 => GAITER | LOWER_FACE | UPPER_HEAD,
        _ => BALACLAVA | GAITER,
    }
}

/// The soldier's faces: the base head and the head shapes the build tool
/// stores as blend shapes on its mesh (`heads` in the soldier kit of
/// `tools/build_character_assets.py`), each with the skin tone that goes with
/// it, multiplied into the skin's albedo (`skin_tone` in
/// `shaders/character.gdshader`; the atlas's skin is light).
pub const HEAD_TONES: [[f32; 3]; 5] = [
    // The base head: a young man, light-skinned.
    [1.0, 1.0, 1.0],
    // Dark-skinned.
    [0.42, 0.34, 0.29],
    // East Asian.
    [0.93, 0.85, 0.74],
    // Older, light-skinned.
    [0.98, 0.94, 0.9],
    // Mixed, olive-brown.
    [0.68, 0.56, 0.46],
];

/// Hair and stubble colours (linear), one picked per soldier (`hair_colour`
/// in shaders/character.gdshader): black, near-black brown, dark brown,
/// mid brown, dark blond, and grey. The older head always greys.
pub const HAIR_COLOURS: [[f32; 3]; 6] = [
    [0.0055, 0.0048, 0.0042],
    [0.0095, 0.0068, 0.0048],
    [0.0137, 0.0077, 0.0042],
    [0.03, 0.017, 0.0085],
    [0.075, 0.05, 0.026],
    [0.1, 0.095, 0.09],
];

/// One soldier's face: which head shape (0 is the base head, which has no
/// blend shape), how far toward it (0.7 to 1, so faces fall between the
/// shapes too), the skin tone, and the hair colour.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Face {
    pub shape: usize,
    pub amount: f32,
    pub tone: [f32; 3],
    pub hair: [f32; 3],
}

impl Face {
    /// The weight of blend shape `index` (shape `index + 1`).
    pub fn blend(&self, index: usize) -> f32 {
        if self.shape == index + 1 {
            self.amount
        } else {
            0.0
        }
    }
}

/// A soldier's face from a per-character seed, independent of the face
/// covering. Zombies keep their own bodies' faces.
pub fn face(seed: u64, team: Team) -> Option<Face> {
    if team == Team::Zombies {
        return None;
    }
    // A different mix of the seed's bits than `hidden_parts` uses.
    let mut x = seed ^ 0x5DEE_CE66_D1CE_4E5B;
    x = (x ^ (x >> 33)).wrapping_mul(0xFF51_AFD7_ED55_8CCD);
    x = (x ^ (x >> 33)).wrapping_mul(0xC4CE_B9FE_1A85_EC53);
    x ^= x >> 33;
    let shape = (x % HEAD_TONES.len() as u64) as usize;
    let amount = 0.7 + 0.3 * ((x >> 16) % 1000) as f32 / 999.0;
    // Dark-skinned and East Asian heads: black or near-black; the older head:
    // grey; the others any but grey.
    let pick = ((x >> 32) % 1000) as usize;
    let hair = match shape {
        1 | 2 => HAIR_COLOURS[pick % 2],
        3 => HAIR_COLOURS[5],
        _ => HAIR_COLOURS[pick % 5],
    };
    Some(Face {
        shape,
        amount,
        tone: HEAD_TONES[shape],
        hair,
    })
}

/// A zombie's hair colour from its seed: any of the soldiers' colours, greyed
/// and dulled by death and ash (the zombie bodies' painted crops all draw in
/// the shader's hair colour, so without this every zombie was dark brown).
pub fn zombie_hair(seed: u64) -> [f32; 3] {
    let mut x = seed ^ 0x9E37_79B9_7F4A_7C15;
    x = (x ^ (x >> 31)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x ^= x >> 29;
    let [r, g, b] = HAIR_COLOURS[(x % HAIR_COLOURS.len() as u64) as usize];
    let grey = 0.2126 * r + 0.7152 * g + 0.0722 * b;
    let ash = 0.3 + 0.3 * ((x >> 20) % 100) as f32 / 99.0;
    [
        r + (grey - r) * ash,
        g + (grey - g) * ash,
        b + (grey - b) * ash,
    ]
}

thread_local! {
    static CHARACTER: RefCell<HashMap<(Team, Kit, bool), Gd<ShaderMaterial>>> =
        RefCell::new(HashMap::new());
    /// Whether first-person materials cut a magnified optic's lens out of the
    /// hands (`clip_first_person_lens`).
    static FIRST_PERSON_CLIP: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static EYE_GLOW: RefCell<Option<Gd<ShaderMaterial>>> = const { RefCell::new(None) };
    static HOUND_EYE_GLOW: RefCell<Option<Gd<ShaderMaterial>>> = const { RefCell::new(None) };
    static ZOMBIE_SHADER: RefCell<Option<Gd<Shader>>> = const { RefCell::new(None) };
    static ZOMBIE_HAIR: RefCell<Option<Gd<ShaderMaterial>>> = const { RefCell::new(None) };
}

/// The imported material name of the zombies' hair cards (a second surface
/// on each zombie body's near mesh; tools/build_character_assets.py).
pub const ZOMBIE_HAIR_MATERIAL: &str = "zombie_hair";

/// The zombies' hair cards (`shaders/zombie_hair.gdshader`): alpha-tested, in
/// one material every zombie's hair shares, on the shared hair atlas.
pub fn zombie_hair_material() -> Gd<ShaderMaterial> {
    ZOMBIE_HAIR.with_borrow_mut(|hair| {
        hair.get_or_insert_with(|| {
            let mut m = ShaderMaterial::new_gd();
            m.set_name(ZOMBIE_HAIR_MATERIAL);
            m.set_shader(&load::<Shader>("res://shaders/zombie_hair.gdshader"));
            if let Ok(texture) =
                try_load::<Texture2D>("res://assets/characters/zombie_hair/zombie_hair_albedo.png")
            {
                m.set_shader_parameter("hair_texture", &texture.to_variant());
            }
            m
        })
        .clone()
    })
}

/// How far a zombie's face goes toward each of its body's head shapes (blend
/// shapes `head_1`.. on the body; `zombie_heads` in
/// tools/build_character_assets.py: wasted, bloated, and heavy-jawed), from
/// its seed: none, one, or two of them mixed, never more than all the way
/// in total, so the same body wears many faces.
pub fn zombie_head(seed: u64, shapes: usize) -> Vec<f32> {
    let mut x = seed ^ 0x2545_F491_4F6C_DD1D;
    let mut next = || {
        x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        x ^= x >> 31;
        (x % 10_000) as f32 / 9_999.0
    };
    // About one in five keeps the body's own face.
    let own = next() < 0.2;
    let mut weights: Vec<f32> = (0..shapes)
        .map(|_| (next() * 1.6 - 0.5).clamp(0.0, 1.0))
        .map(|w| if own { 0.0 } else { w })
        .collect();
    let total: f32 = weights.iter().sum();
    if total > 1.0 {
        for w in &mut weights {
            *w /= total;
        }
    }
    weights
}

/// Release engine objects before GDExtension shutdown, rather than at thread exit.
pub fn clear_cache() {
    CHARACTER.with_borrow_mut(|cache| cache.clear());
    ZOMBIE_HAIR.with_borrow_mut(|hair| *hair = None);
    EYE_GLOW.with_borrow_mut(|eyes| *eyes = None);
    HOUND_EYE_GLOW.with_borrow_mut(|eyes| *eyes = None);
    ZOMBIE_SHADER.with_borrow_mut(|shader| *shader = None);
}

const CHARACTER_SHADER: &str = "res://shaders/character.gdshader";

/// The first-person arms draw with a copy of `character.gdshader` that adds
/// the first-person key light (`crate::viewmodel::first_person_shader`).
/// While the local player's weapon carries a magnified optic, the copy also
/// cuts the optic's lens out of the hands, so the fingers never float in the
/// sight picture. Every character in the world keeps the plain shader: no
/// key and no `discard`, so no cost to the depth prepass.
pub fn clip_first_person_lens(on: bool) {
    FIRST_PERSON_CLIP.with(|clip| clip.set(on));
    let shader = first_person_shader(on);
    CHARACTER.with_borrow_mut(|cache| {
        for ((_, _, viewmodel), material) in cache.iter_mut() {
            if *viewmodel {
                material.set_shader(&shader);
            }
        }
    });
}

/// Zombies draw `character.gdshader` two-sided (`TWO_SIDED`): their necklines
/// are cut open and their hems torn, and with the body removed under the
/// clothes a one-sided garment showed straight through to the far side.
fn zombie_shader() -> Gd<Shader> {
    ZOMBIE_SHADER.with_borrow_mut(|cache| {
        cache
            .get_or_insert_with(|| {
                let source = load::<Shader>(CHARACTER_SHADER);
                let code = source.get_code().to_string();
                if !code.contains("render_mode cull_back,") {
                    godot_warn!("{CHARACTER_SHADER}: no cull_back to make a two-sided copy from");
                    return source;
                }
                let code = code
                    .replacen("render_mode cull_back,", "render_mode cull_disabled,", 1)
                    .replacen(
                        "shader_type spatial;",
                        "shader_type spatial;\n#define TWO_SIDED",
                        1,
                    );
                let mut shader = Shader::new_gd();
                shader.set_code(&code);
                shader
            })
            .clone()
    })
}

fn first_person_shader(clip: bool) -> Gd<Shader> {
    crate::viewmodel::first_person_shader(CHARACTER_SHADER, clip)
}

/// The one material a team's characters of a kit share:
/// `shaders/character.gdshader` with the kit's atlas and the team's colours.
/// `viewmodel` draws it with the first-person projection.
pub fn character_material(team: Team, kit: Kit, viewmodel: bool) -> Gd<ShaderMaterial> {
    CHARACTER.with(|cache| {
        cache
            .borrow_mut()
            .entry((team, kit, viewmodel))
            .or_insert_with(|| build_character(team, kit, viewmodel))
            .clone()
    })
}

/// The material for an imported surface material's name, or None if it is
/// not a character material.
pub fn material_for(name: &str, team: Team, viewmodel: bool) -> Option<Gd<ShaderMaterial>> {
    if name == ZOMBIE_HAIR_MATERIAL {
        return Some(zombie_hair_material());
    }
    Kit::from_material_name(name).map(|kit| character_material(team, kit, viewmodel))
}

/// The tiling skin micro-detail (tools/build_skin_detail.py) and how many of
/// its tiles fit across the soldier atlas. Its skin is packed at about 3.0 m
/// per atlas unit (`skin_texel_scale` in tools/build_character_assets.py
/// prints it after a build), so 30 lay each 5 cm tile over 10 cm of skin:
/// twice life size, so it still breaks the highlight at a metre.
const SKIN_DETAIL: &str = "res://assets/characters/skin_detail.png";
const SKIN_DETAIL_SCALE: f32 = 30.0;

/// How deep the first-person arms' normal map is drawn (1 is as baked).
const ARMS_NORMAL_STRENGTH: f32 = 2.2;

/// Bit masks over [`ROLES`]: (tinted, hidden, emissive).
pub fn role_masks(team: Team) -> (i32, i32, i32) {
    let mut tinted = 0;
    let mut hidden_mask = 0;
    let mut emissive = 0;
    for (i, role) in ROLES.iter().enumerate() {
        if TINTED.contains(role) {
            tinted |= 1 << i;
        }
        if hidden(team, role) {
            hidden_mask |= 1 << i;
        }
        if *role == "accent" && team != Team::Zombies {
            emissive |= 1 << i;
        }
    }
    (tinted, hidden_mask, emissive)
}

fn build_character(team: Team, kit: Kit, viewmodel: bool) -> Gd<ShaderMaterial> {
    let mut m = ShaderMaterial::new_gd();
    m.set_name(&format!("{team:?}_{kit:?}"));
    m.set_shader(&if viewmodel {
        first_person_shader(FIRST_PERSON_CLIP.with(std::cell::Cell::get))
    } else if matches!(kit, Kit::Zombie(_)) {
        zombie_shader()
    } else {
        load::<Shader>(CHARACTER_SHADER)
    });
    let mut colours: PackedColorArray = ROLES.iter().map(|role| colour(team, role)).collect();
    colours.resize(16);
    let (mut tinted, hidden_mask, emissive) = role_masks(team);
    if matches!(kit, Kit::Zombie(_)) {
        tinted = 0;
    }
    m.set_shader_parameter("palette", &colours.to_variant());
    m.set_shader_parameter("tinted_roles", &tinted.to_variant());
    m.set_shader_parameter("emissive_roles", &emissive.to_variant());
    m.set_shader_parameter("hidden_roles", &hidden_mask.to_variant());
    m.set_shader_parameter("viewmodel", &viewmodel.to_variant());
    if kit == Kit::Arms {
        // The first-person gloves' baked relief (knuckle pads, flex ridges,
        // seams) is a few tenths of a millimetre, a faint map at the
        // distance the player sees it; drawn deeper so the gloves do not read
        // as smooth clay.
        m.set_shader_parameter("normal_strength", &ARMS_NORMAL_STRENGTH.to_variant());
    }
    let zombie = if team == Team::Zombies { 1.0 } else { 0.0 };
    m.set_shader_parameter("zombie", &zombie.to_variant());
    // A faint rim in the team's accent, so a dark silhouette still separates
    // from a dark background at night and indoors.
    let (rim, energy) = match team {
        Team::Allies => (Color::from_rgb(0.55, 0.7, 0.9), 0.05),
        Team::Enemies => (Color::from_rgb(0.9, 0.45, 0.3), 0.07),
        // Zombies: the fire-glow sky's warm edge, so a body in moonlight or
        // shade still separates from the dark (its eyes do the rest).
        Team::Zombies => (Color::from_rgb(0.8, 0.52, 0.4), 0.14),
    };
    if !viewmodel {
        m.set_shader_parameter("rim_colour", &rim.to_variant());
        m.set_shader_parameter("rim_energy", &energy.to_variant());
    }
    if team == Team::Zombies && !viewmodel {
        // The night fill (`night_fill` in the shader): moonlit sky.
        m.set_shader_parameter("night_fill", &ZOMBIE_NIGHT_FILL.to_variant());
        m.set_shader_parameter("night_fill_energy", &ZOMBIE_NIGHT_FILL_ENERGY.to_variant());
    }
    // Cloth sheen: the dark team needs more to keep its form.
    let sheen = match team {
        Team::Allies => 0.15,
        Team::Enemies => 0.35,
        Team::Zombies => 0.1,
    };
    m.set_shader_parameter("cloth_sheen", &sheen.to_variant());
    if kit == Kit::Soldier
        && let Ok(detail) = try_load::<Texture2D>(SKIN_DETAIL)
    {
        m.set_shader_parameter("skin_detail", &detail.to_variant());
        m.set_shader_parameter("skin_detail_scale", &SKIN_DETAIL_SCALE.to_variant());
    }
    let dir = kit.dir();
    for (param, map) in [
        ("albedo_texture", "albedo"),
        ("normal_texture", "normal"),
        ("orm_texture", "orm"),
    ] {
        let path = format!("res://assets/characters/{dir}/{dir}_{map}.png");
        if let Ok(texture) = try_load::<Texture2D>(&path) {
            m.set_shader_parameter(param, &texture.to_variant());
        }
    }
    m
}

/// The sky light a zombie's own shader adds (sRGB colour, and its share of
/// the albedo): the light probes under a roof lit zombies far darker than
/// the baked floor they stood on, so in shade they drew as black cut-outs
/// (`night_fill` in shaders/character.gdshader).
/// At 0.25 and a bluer sky it washed a fire-lit front toward lavender on
/// High; at 0.18 the fire keeps its warmth and shade still reads.
const ZOMBIE_NIGHT_FILL: Color = Color::from_rgb(0.66, 0.71, 0.9);
const ZOMBIE_NIGHT_FILL_ENERGY: f32 = 0.18;

/// A zombie's eye glow (`shaders/zombie_eye_glow.gdshader`): one material
/// every zombie's eyes share, so they batch.
pub fn zombie_eye_material() -> Gd<ShaderMaterial> {
    EYE_GLOW.with_borrow_mut(|eyes| {
        eyes.get_or_insert_with(|| {
            let mut m = ShaderMaterial::new_gd();
            m.set_shader(&load::<Shader>("res://shaders/zombie_eye_glow.gdshader"));
            m.set_shader_parameter("colour", &ZOMBIE_EYE_COLOUR.to_variant());
            m
        })
        .clone()
    })
}

/// A hound's eye glow: the zombies' glow cards in the hound's cold light.
pub fn hound_eye_material() -> Gd<ShaderMaterial> {
    HOUND_EYE_GLOW.with_borrow_mut(|eyes| {
        eyes.get_or_insert_with(|| {
            let mut m = ShaderMaterial::new_gd();
            m.set_shader(&load::<Shader>("res://shaders/zombie_eye_glow.gdshader"));
            m.set_shader_parameter("colour", &HOUND_EYE_COLOUR.to_variant());
            // Below the zombies' 4: in the hound's narrow sockets the cards
            // read as flares that wash out the head.
            m.set_shader_parameter("energy", &2.6_f32.to_variant());
            // Set on the sides of a long skull: pulled further toward the
            // camera so the brow and muzzle do not hide them head-on.
            m.set_shader_parameter("pull", &0.07_f32.to_variant());
            m
        })
        .clone()
    })
}

/// The colour hounds' eyes burn (sRGB): the cold blue-white of their cracks.
pub const HOUND_EYE_COLOUR: Color = Color::from_rgb(0.6, 0.82, 1.0);

/// The colour zombies' eyes burn (sRGB): Black Ops' amber.
pub const ZOMBIE_EYE_COLOUR: Color = Color::from_rgb(1.0, 0.62, 0.15);

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn roles_fit_the_vertex_encoding() {
        assert!(ROLES.len() <= 16);
        for role in TINTED {
            assert!(role_index(role).is_some(), "{role}");
        }
    }

    #[test]
    fn teams_differ_in_value_first() {
        // Relative luminance (linear) of the large areas: allies light, enemies dark.
        let lin = |v: f32| {
            if v <= 0.04045 {
                v / 12.92
            } else {
                ((v + 0.055) / 1.055).powf(2.4)
            }
        };
        let lum = |c: Color| 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
        for role in ["uniform", "pants", "vest", "helmet"] {
            let a = lum(colour(Team::Allies, role));
            let e = lum(colour(Team::Enemies, role));
            assert!(a > e * 4.0, "{role}: allies {a} enemies {e}");
        }
    }

    #[test]
    fn every_character_wears_at_most_one_face_covering() {
        for seed in 0..9 {
            let hidden = hidden_parts(seed, Team::Allies);
            let worn = !hidden & (BALACLAVA | GAITER);
            assert!(worn.count_ones() <= 1, "seed {seed}");
            // Skin under a covering is hidden; bare skin is shown.
            assert_eq!(worn != 0, hidden & LOWER_FACE != 0, "seed {seed}");
        }
    }

    #[test]
    fn every_face_turns_up_and_blends_one_shape() {
        let mut seen = [false; HEAD_TONES.len()];
        for seed in 0..200 {
            let face = face(seed, Team::Allies).unwrap();
            seen[face.shape] = true;
            assert!((0.7..=1.0).contains(&face.amount), "seed {seed}");
            let blended = (0..HEAD_TONES.len() - 1)
                .filter(|&i| face.blend(i) > 0.0)
                .count();
            assert_eq!(blended, usize::from(face.shape > 0), "seed {seed}");
        }
        assert!(seen.iter().all(|&s| s), "{seen:?}");
        assert_eq!(face(7, Team::Zombies), None);
    }

    #[test]
    fn every_zombie_kit_is_found_by_its_material() {
        for (i, dir) in ZOMBIE_KITS.iter().enumerate() {
            let kit = Kit::from_material_name(&format!("character_{dir}"));
            assert_eq!(kit, Some(Kit::Zombie(i as u8)));
            assert_eq!(kit.unwrap().dir(), *dir);
        }
        assert_eq!(Kit::from_material_name("character_zombie_z"), None);
    }

    #[test]
    fn zombies_hair_varies() {
        let colours: std::collections::HashSet<[u32; 3]> = (0..64u64)
            .map(|seed| zombie_hair(seed).map(|c| (c * 1e5) as u32))
            .collect();
        assert!(colours.len() > 8);
    }

    #[test]
    fn zombie_faces_mix_their_bodys_head_shapes() {
        let mut bare = 0;
        let mut used = [false; 3];
        for seed in 0..300u64 {
            let w = zombie_head(seed, 3);
            assert_eq!(w.len(), 3);
            assert!(
                w.iter().all(|v| (0.0..=1.0).contains(v)),
                "seed {seed}: {w:?}"
            );
            assert!(w.iter().sum::<f32>() <= 1.0001, "seed {seed}: {w:?}");
            if w.iter().all(|&v| v == 0.0) {
                bare += 1;
            }
            for (i, &v) in w.iter().enumerate() {
                used[i] |= v > 0.5;
            }
        }
        // Some keep the body's own face; every shape turns up strongly.
        assert!((30..120).contains(&bare), "{bare}");
        assert!(used.iter().all(|&u| u), "{used:?}");
        assert!(zombie_head(5, 0).is_empty());
    }

    #[test]
    fn every_zombie_wears_one_of_each_gore_pair() {
        let mut seen = std::collections::HashSet::new();
        for seed in 0..1000u64 {
            let hidden = hidden_parts(seed, Team::Zombies);
            for (on, off) in [
                (RIBS_OPEN, RIBS_CLOSED),
                (ARM_OFF, ARM_ON),
                (SHOULDER_OFF, SHOULDER_ON),
                (SCALP_OFF, SCALP_ON),
            ] {
                assert_eq!(
                    (hidden & on != 0) as u8 + (hidden & off != 0) as u8,
                    1,
                    "seed {seed}"
                );
            }
            // The jaw: one of intact, torn off, or hanging.
            let jaw = [JAW_ON, JAW_OFF, JAW_HANGING]
                .iter()
                .filter(|&&g| hidden & g == 0)
                .count();
            assert_eq!(jaw, 1, "seed {seed}");
            let gore = [RIBS_CLOSED, JAW_ON, ARM_ON, SHOULDER_ON, SCALP_ON]
                .iter()
                .filter(|&&g| hidden & g != 0)
                .count();
            assert!(gore <= 2, "seed {seed}");
            seen.insert(hidden);
        }
        // Whole, every wound alone, both jaw tears, and pairs turn up.
        assert!(seen.len() >= 20, "{}", seen.len());
        for g in [
            RIBS_OPEN,
            JAW_OFF,
            JAW_HANGING,
            ARM_OFF,
            SHOULDER_OFF,
            SCALP_OFF,
        ] {
            assert!(
                (0..1000u64).any(|s| hidden_parts(s, Team::Zombies) & g == 0),
                "{g:#x} never worn"
            );
        }
    }

    #[test]
    fn zombies_lose_their_helmets() {
        let (_, hidden, emissive) = role_masks(Team::Zombies);
        assert_ne!(hidden & (1 << role_index("helmet").unwrap()), 0);
        assert_eq!(emissive, 0);
        let (_, hidden, _) = role_masks(Team::Allies);
        assert_eq!(hidden, 0);
    }
}
