//! Caches that hold engine objects, emptied before the engine goes.
//!
//! A plain `thread_local!` that holds a `Gd` lets go of it when the thread
//! ends. For the main thread that is after Godot has shut down, so godot-rust
//! panics inside the destructor and the process aborts: the player quits and
//! the game crashes. Keep engine objects in an [`EngineCache`] instead. It
//! signs itself up on first use, and [`clear_all`] empties every one while the
//! engine still runs.

use std::cell::{Cell, RefCell};
use std::thread::LocalKey;

thread_local! {
    /// How to empty each cache in use.
    static CLEARERS: RefCell<Vec<Box<dyn Fn()>>> = const { RefCell::new(Vec::new()) };
}

/// A `thread_local!` that may hold engine objects:
/// `static MESHES: EngineCache<HashMap<String, Gd<Mesh>>> = EngineCache::default();`
#[derive(Default)]
pub struct EngineCache<T> {
    value: RefCell<T>,
    listed: Cell<bool>,
}

/// What `LocalKey<RefCell<T>>` offers, for an [`EngineCache`].
pub trait EngineCacheKey<T> {
    fn with_borrow<R>(&'static self, read: impl FnOnce(&T) -> R) -> R;
    fn with_borrow_mut<R>(&'static self, change: impl FnOnce(&mut T) -> R) -> R;
}

impl<T: Default> EngineCacheKey<T> for LocalKey<EngineCache<T>> {
    fn with_borrow<R>(&'static self, read: impl FnOnce(&T) -> R) -> R {
        self.with(|cache| read(&cache.value.borrow()))
    }

    fn with_borrow_mut<R>(&'static self, change: impl FnOnce(&mut T) -> R) -> R {
        self.with(|cache| {
            if !cache.listed.replace(true) {
                CLEARERS.with_borrow_mut(|clearers| {
                    clearers.push(Box::new(|| {
                        // Dropped after the borrow ends, since letting go of an
                        // object can run code that uses the cache.
                        drop(self.with(|cache| cache.value.take()));
                    }));
                });
            }
            change(&mut cache.value.borrow_mut())
        })
    }
}

/// Empties every cache in use on this thread. They stay usable, and are
/// emptied again by the next call.
pub fn clear_all() {
    CLEARERS.with_borrow(|clearers| {
        for clear in clearers {
            clear();
        }
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::rc::Rc;

    thread_local! {
        static FIRST: EngineCache<Vec<Rc<()>>> = EngineCache::default();
        static SECOND: EngineCache<Option<Rc<()>>> = EngineCache::default();
    }

    #[test]
    fn clearing_lets_go_of_everything_held() {
        let object = Rc::new(());
        for _ in 0..2 {
            FIRST.with_borrow_mut(|cache| cache.push(object.clone()));
            FIRST.with_borrow_mut(|cache| cache.push(object.clone()));
            SECOND.with_borrow_mut(|cache| *cache = Some(object.clone()));
            assert_eq!(Rc::strong_count(&object), 4);
            clear_all();
            assert_eq!(Rc::strong_count(&object), 1);
            assert!(FIRST.with_borrow(Vec::is_empty));
        }
    }
}
