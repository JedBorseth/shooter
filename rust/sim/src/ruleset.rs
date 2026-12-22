//! The items the ranked game does not offer, from one data file
//! (`godot/data/ruleset.ron`).
//!
//! Competitive Call of Duty plays with a list of restricted weapons,
//! attachments, perks, and equipment. The items themselves stay in the game:
//! deleting one line of the file offers an item again. [`Class::validate`]
//! (and so the server) refuses a class that uses a restricted item, the menus
//! list only [allowed](Ruleset) ones, and bots pick from the same lists.
//!
//! The file is compiled in, so a client and a server of the same build always
//! agree on it.
//!
//! [`Class::validate`]: crate::class::Class::validate

use std::sync::LazyLock;

use serde::Deserialize;

use crate::class::Wildcard;
use crate::equipment;
use crate::perk::Perk;
use crate::weapon::{Attachment, WeaponId};

/// The restricted items, by the keys their files, classes, and menus use.
#[derive(Clone, Debug, Default, PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Ruleset {
    weapons: Vec<String>,
    attachments: Vec<String>,
    equipment: Vec<String>,
    perks: Vec<String>,
    wildcards: Vec<String>,
}

static RANKED: LazyLock<Ruleset> = LazyLock::new(|| {
    ron::from_str(include_str!("../../../godot/data/ruleset.ron"))
        .expect("godot/data/ruleset.ron is not a valid ruleset")
});

/// The rules every match plays with.
pub fn ranked() -> &'static Ruleset {
    &RANKED
}

fn free(restricted: &[String], key: &str) -> bool {
    !restricted.iter().any(|k| k == key)
}

impl Ruleset {
    /// Whether a class may carry this weapon (an attachment variant counts as
    /// its plain weapon).
    pub fn weapon(&self, id: WeaponId) -> bool {
        free(&self.weapons, id.def().model_key())
    }

    pub fn attachment(&self, attachment: Attachment) -> bool {
        free(&self.attachments, attachment.key())
    }

    pub fn equipment(&self, kind: equipment::Kind) -> bool {
        free(&self.equipment, kind.key())
    }

    pub fn perk(&self, perk: Perk) -> bool {
        free(&self.perks, perk.key())
    }

    pub fn wildcard(&self, wildcard: Wildcard) -> bool {
        free(&self.wildcards, wildcard.key())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A misspelt key would silently restrict nothing.
    #[test]
    fn every_restricted_key_names_an_item() {
        let rules = ranked();
        for key in &rules.weapons {
            assert!(
                WeaponId::by_key(key).is_some_and(|id| id.def().plain()),
                "{key}"
            );
        }
        for key in &rules.attachments {
            assert!(Attachment::from_key(key).is_some(), "{key}");
        }
        for key in &rules.equipment {
            assert!(equipment::Kind::by_key(key).is_some(), "{key}");
        }
        for key in &rules.perks {
            assert!(Perk::by_key(key).is_some(), "{key}");
        }
        for key in &rules.wildcards {
            assert!(Wildcard::by_key(key).is_some(), "{key}");
        }
    }

    #[test]
    fn the_ranked_list_restricts_what_competitive_play_does() {
        let rules = ranked();
        for key in ["lsw6", "dm7", "m870", "sg12", "rl4"] {
            assert!(!rules.weapon(WeaponId::expect(key)), "{key}");
        }
        for key in [
            "m4", "ak47", "br3", "kr12", "pdw9", "bp9", "cq10", "m40", "m1911",
        ] {
            assert!(rules.weapon(WeaponId::expect(key)), "{key}");
        }
        assert!(
            !rules.weapon(WeaponId::expect("lsw6+grip")),
            "nor a variant"
        );
        assert!(!rules.equipment(equipment::Kind::Flash));
        assert!(rules.equipment(equipment::Kind::Smoke));
        assert!(rules.equipment(equipment::Kind::Frag));
        assert!(!rules.wildcard(Wildcard::Overkill));
        assert!(!rules.perk(Perk::Scavenger));
        assert!(rules.perk(Perk::Lightweight));
    }

    #[test]
    fn deleting_a_line_offers_the_item_again() {
        let text = include_str!("../../../godot/data/ruleset.ron");
        let without: String = text
            .lines()
            .filter(|line| !line.contains("\"m870\""))
            .map(|line| format!("{line}\n"))
            .collect();
        let rules: Ruleset = ron::from_str(&without).unwrap();
        assert!(rules.weapon(WeaponId::expect("m870")));
        assert!(!rules.weapon(WeaponId::expect("sg12")));
    }
}
