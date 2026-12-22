//! The light a smoke grenade's cloud hangs in.
//!
//! Lighting every pixel of a cloud the engine's way cost 2 ms of the graphics
//! card's frame with one round the camera, and drew the shadow of a roof
//! across it as a hard line. Real smoke hands light on from puff to puff, so
//! it has no such line. A cloud hangs still, so the light is worked out once,
//! when it pops, at [`SIDE`] cubed points across it: whether the sun reaches
//! each (a ray), and the baked light there (the map's light probes, read the
//! way the renderer reads them for a moving object). `smoke_core.gdshader`
//! blends between the points, which softens a shadow's edge over a metre and
//! a half and costs it one texture read.
//!
//! The rays are spread over the cloud's first [`SIDE`] frames, when it is
//! still a few centimetres across.

use godot::classes::image::Format;
use godot::classes::{
    DirectionalLight3D, IRefCounted, Image, ImageTexture3D, LightmapGi,
    PhysicsRayQueryParameters3D, RenderingServer,
};
use godot::prelude::*;

use crate::engine_cache::{EngineCache, EngineCacheKey};
use crate::target::WORLD_LAYER;

/// Points along each side of the box round the cloud.
const SIDE: usize = 8;
/// How far a point's ray to the sun looks for a roof (metres).
const SUN_REACH: f32 = 60.0;
/// Points under the ground are moved up to this height over it.
const OFF_GROUND: f32 = 0.3;
/// How much of the light from above counts over the light from all round, for
/// the light a point gets from the probes.
const FROM_ABOVE: f32 = 0.5;
/// The light all round in a map without baked probes.
const UNBAKED: Color = Color::from_rgb(0.32, 0.35, 0.4);
/// The spherical harmonics' first two bands as light on a surface.
const BAND_0: f32 = 0.886_227;
const BAND_1: f32 = 1.023_327;
/// Colours the bake keeps for each probe.
const TERMS: usize = 9;

thread_local! {
    static MAP: EngineCache<Option<MapLight>> = EngineCache::default();
}

/// The light on a map: its sun, and its probes.
struct MapLight {
    sun: Option<Gd<DirectionalLight3D>>,
    baked: Option<Gd<LightmapGi>>,
    probes: Option<Probes>,
    scene: InstanceId,
}

/// A bake's light probes: the tetrahedra between them, and a tree of planes
/// that finds the one a point is in.
struct Probes {
    points: PackedVector3Array,
    terms: PackedColorArray,
    corners: PackedInt32Array,
    tree: PackedInt32Array,
}

impl Probes {
    fn of(lightmap: &Gd<LightmapGi>) -> Option<Self> {
        let rid = lightmap.get_light_data()?.get_rid();
        let server = RenderingServer::singleton();
        let probes = Self {
            points: server.lightmap_get_probe_capture_points(rid),
            terms: server.lightmap_get_probe_capture_sh(rid),
            corners: server.lightmap_get_probe_capture_tetrahedra(rid),
            tree: server.lightmap_get_probe_capture_bsp_tree(rid),
        };
        let whole = !probes.tree.is_empty()
            && !probes.corners.is_empty()
            && probes.terms.len() == probes.points.len() * TERMS;
        whole.then_some(probes)
    }

    /// The light at `at` (in the bake's space), as `LightStorage::
    /// lightmap_tap_sh_light` finds it for a moving object.
    fn light(&self, at: Vector3) -> Option<Color> {
        let tree = self.tree.as_slice();
        let mut node = 0;
        while node >= 0 {
            // Four floats (a plane), then the nodes over and under it.
            let part = tree.get(node as usize * 6..node as usize * 6 + 6)?;
            let [x, y, z, d] = [0, 1, 2, 3].map(|i| f32::from_bits(part[i] as u32));
            let next = if Vector3::new(x, y, z).dot(at) > d {
                part[4]
            } else {
                part[5]
            };
            if next >= 0 && next <= node {
                return None;
            }
            node = next;
        }
        let cell = (node.checked_neg()? - 1) as usize;
        let corners = self.corners.as_slice().get(cell * 4..cell * 4 + 4)?;
        let points = self.points.as_slice();
        let p = |i: usize| points.get(corners[i] as usize).copied();
        let shares = shares(at, [p(0)?, p(1)?, p(2)?, p(3)?]);
        let mut light = [0.0_f32; 3];
        for (corner, share) in corners.iter().zip(shares) {
            let first = *corner as usize * TERMS;
            let terms = self.terms.as_slice().get(first..first + TERMS)?;
            for (channel, sum) in light.iter_mut().enumerate() {
                let of = |c: Color| [c.r, c.g, c.b][channel];
                *sum += share.clamp(0.0, 1.0)
                    * (BAND_0 * of(terms[0]) + BAND_1 * FROM_ABOVE * of(terms[1]));
            }
        }
        let [r, g, b] = light.map(|c| c.max(0.0));
        Some(Color::from_rgb(r, g, b))
    }
}

/// How much of each corner of a tetrahedron is at `at` (they sum to 1).
fn shares(at: Vector3, [a, b, c, d]: [Vector3; 4]) -> [f32; 4] {
    let volume = |p: Vector3, q: Vector3, r: Vector3| p.dot(q.cross(r));
    let whole = volume(b - a, c - a, d - a);
    if whole.abs() < 1e-9 {
        return [1.0, 0.0, 0.0, 0.0];
    }
    let of_b = volume(at - a, c - a, d - a) / whole;
    let of_c = volume(b - a, at - a, d - a) / whole;
    let of_d = volume(b - a, c - a, at - a) / whole;
    [1.0 - of_b - of_c - of_d, of_b, of_c, of_d]
}

/// The light in one cloud, as a texture (see the module's notes): RGB the
/// light all round, linear; A how much of the sun gets there.
#[derive(GodotClass)]
#[class(base=RefCounted)]
pub struct SmokeLight {
    texture: Gd<ImageTexture3D>,
    /// Whether the texture has a size yet.
    sized: bool,
    /// The texture's values, x fastest, then y, then z.
    values: Vec<f32>,
    corner: Vector3,
    step: f32,
    floor: f32,
    toward_sun: Option<Vector3>,
    /// The next slice (along z) to look for the sun from.
    slice: usize,
    base: Base<RefCounted>,
}

#[godot_api]
impl IRefCounted for SmokeLight {
    fn init(base: Base<RefCounted>) -> Self {
        Self {
            texture: ImageTexture3D::new_gd(),
            sized: false,
            values: Vec::new(),
            corner: Vector3::ZERO,
            step: 0.0,
            floor: f32::MIN,
            toward_sun: None,
            slice: SIDE,
            base,
        }
    }
}

#[godot_api]
impl SmokeLight {
    /// Starts on a cloud round `centre` in the map `from` is in, over ground
    /// at height `ground`: the baked light at once, the sun as at its middle
    /// until [`Self::advance`] has looked everywhere.
    #[func]
    fn begin(&mut self, from: Gd<Node3D>, centre: Vector3, radius: f32, ground: f32) {
        self.step = radius * 2.0 / SIDE as f32;
        self.corner = centre - Vector3::ONE * (radius - self.step / 2.0);
        self.floor = ground + OFF_GROUND;
        self.slice = 0;
        let (toward_sun, probes) = with_map(&from, |map| {
            let sun = map.sun.as_ref();
            self.toward_sun = sun.map(|s| s.get_global_basis().col_c().normalized_or_zero());
            let into_bake = map.baked.as_ref().map_or(Transform3D::IDENTITY, |b| {
                b.get_global_transform().affine_inverse()
            });
            let light = (0..SIDE * SIDE * SIDE)
                .map(|i| {
                    let at = into_bake * self.point(i);
                    map.probes
                        .as_ref()
                        .map_or(UNBAKED, |p| p.light(at).unwrap_or(Color::BLACK))
                })
                .collect::<Vec<_>>();
            (self.toward_sun, light)
        });
        let sunny = toward_sun.is_some_and(|sun| sees_sun(&from, centre, sun));
        self.values = probes
            .iter()
            .flat_map(|c| [c.r, c.g, c.b, f32::from(sunny)])
            .collect();
        self.write();
    }

    /// Looks for the sun from one more slice of the cloud. Whether that was
    /// the last: the texture and [`Self::sunlit`] have changed.
    #[func]
    fn advance(&mut self, from: Gd<Node3D>) -> bool {
        if self.slice >= SIDE {
            return false;
        }
        let Some(sun) = self.toward_sun else {
            self.slice = SIDE;
            return false;
        };
        let first = self.slice * SIDE * SIDE;
        for i in first..first + SIDE * SIDE {
            let sunny = sees_sun(&from, self.point(i), sun);
            self.values[i * 4 + 3] = f32::from(sunny);
        }
        self.slice += 1;
        let done = self.slice == SIDE;
        if done {
            self.write();
        }
        done
    }

    /// The texture. The same one for every cloud this lights.
    #[func]
    fn texture(&self) -> Gd<ImageTexture3D> {
        self.texture.clone()
    }

    /// The sun's colour and strength (linear) in the map `from` is in.
    #[func]
    fn sun_colour(from: Gd<Node3D>) -> Vector3 {
        with_map(&from, |map| {
            map.sun.as_ref().map_or(Vector3::ZERO, |sun| {
                let colour = sun.get_color().srgb_to_linear();
                let strength = sun.get_param(godot::classes::light_3d::Param::ENERGY);
                Vector3::new(colour.r, colour.g, colour.b) * strength
            })
        })
    }

    /// The way to the sun (straight up without one).
    #[func]
    fn toward_sun(&self) -> Vector3 {
        self.toward_sun.unwrap_or(Vector3::UP)
    }

    /// How much of the cloud the sun reaches (0 to 1).
    #[func]
    fn sunlit(&self) -> f32 {
        let points = (self.values.len() / 4).max(1);
        self.values.iter().skip(3).step_by(4).sum::<f32>() / points as f32
    }

    /// Light at the middle of the cloud: RGB all round, A the sun (tests).
    #[func]
    fn middle(&self) -> Color {
        let half = SIDE / 2;
        let i = (half * SIDE * SIDE + half * SIDE + half) * 4;
        self.values
            .get(i..i + 4)
            .map_or(Color::BLACK, |v| Color::from_rgba(v[0], v[1], v[2], v[3]))
    }
}

impl SmokeLight {
    fn point(&self, i: usize) -> Vector3 {
        let [x, y, z] = [i % SIDE, i / SIDE % SIDE, i / SIDE / SIDE].map(|k| k as f32);
        let mut at = self.corner + Vector3::new(x, y, z) * self.step;
        at.y = at.y.max(self.floor);
        at
    }

    fn write(&mut self) {
        let side = SIDE as i32;
        let slices: Array<Gd<Image>> = self
            .values
            .as_chunks::<{ SIDE * SIDE * 4 }>()
            .0
            .iter()
            .filter_map(|slice| {
                let bytes: PackedByteArray = slice.iter().flat_map(|v| v.to_ne_bytes()).collect();
                let mut image = Image::create_from_data(side, side, false, Format::RGBAF, &bytes)?;
                image.convert(Format::RGBAH);
                Some(image)
            })
            .collect();
        if self.sized {
            self.texture.update(&slices);
        } else {
            self.texture
                .create(Format::RGBAH, side, side, side, false, &slices);
            self.sized = true;
        }
    }
}

fn sees_sun(from: &Gd<Node3D>, at: Vector3, toward: Vector3) -> bool {
    let Some(mut space) = from
        .get_world_3d()
        .and_then(|world| world.get_direct_space_state())
    else {
        return true;
    };
    PhysicsRayQueryParameters3D::create_ex(at, at + toward * SUN_REACH)
        .collision_mask(WORLD_LAYER)
        .done()
        .is_none_or(|query| space.intersect_ray(&query).is_empty())
}

/// The light on the map `from` is in, looked up once per map.
fn with_map<R>(from: &Gd<Node3D>, read: impl FnOnce(&MapLight) -> R) -> R {
    let root = from.get_tree().get_root();
    let scene = root.instance_id();
    MAP.with_borrow_mut(|cached| {
        let current = cached.as_ref().is_some_and(|map| {
            let sun = map
                .sun
                .as_ref()
                .is_some_and(|s| s.is_instance_valid() && s.is_inside_tree());
            let baked = map
                .baked
                .as_ref()
                .is_none_or(|b| b.is_instance_valid() && b.is_inside_tree());
            map.scene == scene && sun && baked
        });
        if !current {
            *cached = None;
        }
        let map = cached.get_or_insert_with(|| {
            let find = |class: &str| {
                root.find_children_ex("*")
                    .type_(class)
                    .recursive(true)
                    .owned(false)
                    .done()
            };
            let sun = find("DirectionalLight3D")
                .iter_shared()
                .filter_map(|n| n.try_cast::<DirectionalLight3D>().ok())
                .find(|light| light.is_visible());
            let baked = find("LightmapGI")
                .iter_shared()
                .find_map(|n| n.try_cast::<LightmapGi>().ok());
            let probes = baked.as_ref().and_then(Probes::of);
            MapLight {
                sun,
                baked,
                probes,
                scene,
            }
        });
        read(map)
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shares_of_a_tetrahedron() {
        let corners = [Vector3::ZERO, Vector3::RIGHT, Vector3::UP, Vector3::BACK];
        assert_eq!(shares(Vector3::ZERO, corners), [1.0, 0.0, 0.0, 0.0]);
        assert_eq!(shares(Vector3::UP, corners), [0.0, 0.0, 1.0, 0.0]);
        let middle = shares(Vector3::new(0.25, 0.25, 0.25), corners);
        assert!(middle.iter().all(|s| (s - 0.25).abs() < 1e-6));
    }
}
