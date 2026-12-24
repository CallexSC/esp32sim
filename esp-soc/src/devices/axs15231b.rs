//! AXS15231B QSPI glass. See .docs/WAVESHARE_TOUCH349_HARDWARE.md for the wire contract.
use super::dcs_panel::DcsPanel;
use crate::board::{BoardEdge, VirtualCycle};

pub struct Axs15231b {
    pub ram: DcsPanel,
    pending: usize,
    cycle: VirtualCycle,
    half: u64,
    next: Option<u64>,
    pub level: bool,
    edges: Vec<BoardEdge>,
}

impl Axs15231b {
    pub fn new(hz: u64) -> Self {
        Self { ram: DcsPanel::new(172, 640), pending: 0, cycle: 0, half: (hz / 120).max(1),
               next: None, level: false, edges: Vec::new() }
    }

    pub fn reset(&mut self) {
        self.ram.reset();
        self.pending = 0;
        self.tear(false);
    }

    fn tear(&mut self, enable: bool) {
        if enable {
            if self.next.is_none() { self.next = self.cycle.checked_add(self.half); }
        } else {
            self.next = None;
            if self.level { self.edge(self.cycle); }
        }
    }

    fn edge(&mut self, cycle: u64) {
        self.level = !self.level;
        self.edges.push(BoardEdge { cycle, pin: 21, level: self.level });
    }

    pub fn next_deadline(&self) -> Option<u64> { self.next }
    pub fn take_edges(&mut self) -> Vec<BoardEdge> { std::mem::take(&mut self.edges) }
    pub fn advance_to(&mut self, cycle: u64) {
        while let Some(at) = self.next.filter(|&at| at <= cycle) {
            self.edge(at);
            self.next = at.checked_add(self.half);
        }
        self.cycle = cycle;
    }

    /// One GPSPI transfer. esp_lcd sends the 32-bit prefix separately, then
    /// one GDMA chain. Never search a chain (even its first word) for opcodes.
    pub fn transfer(&mut self, tx: &[u8]) {
        if self.pending != 0 { self.data(tx); return; }
        let &[op, 0, cmd, 0, ref bytes @ ..] = tx else { return };
        match (op, cmd) {
            (2, 1) => { self.reset(); return; }
            (2, 0x34) => { self.tear(false); return; }
            (2, 0x35) => {
                self.tear(true);
                self.ram.dc = false;
                self.ram.byte(cmd);
                self.ram.dc = true;
                self.pending = 1;
            }
            (2, 0x10 | 0x11 | 0x13 | 0x20 | 0x21 | 0x28 | 0x29 | 0x2a | 0x2b | 0x36 | 0x3a) |
            (0x32, 0x2c | 0x3c) => {
                if cmd == 0x3c { self.ram.resume_write(); }
                else { self.ram.dc = false; self.ram.byte(cmd); self.ram.dc = true; }
                self.pending = match cmd {
                    0x2a | 0x2b => 4, 0x36 | 0x3a => 1,
                    0x2c | 0x3c => usize::MAX, _ => 0,
                };
            }
            _ => return,
        }
        if !bytes.is_empty() { self.data(bytes); }
    }

    fn data(&mut self, bytes: &[u8]) {
        let color = self.pending == usize::MAX;
        if !color || self.ram.colmod & 7 == 5 {
            for &b in bytes.iter().take(self.pending) { self.ram.byte(b); }
        }
        self.pending = if color { 0 } else { self.pending.saturating_sub(bytes.len()) };
    }

    pub fn landscape(&self) -> Vec<u16> {
        let mut out = vec![0; 640 * 172];
        if self.ram.on && !self.ram.sleeping {
            for (i, &px) in self.ram.gram.iter().enumerate() {
                let rgb = if self.ram.madctl & 8 == 0 { px } else { px >> 11 | (px & 0x7e0) | px << 11 };
                out[(171 - i % 172) * 640 + i / 172] = if self.ram.inverted { !rgb } else { rgb };
            }
        }
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn native_chunks_to_landscape() {
        let mut p = Axs15231b::new(240_000_000);
        for cmd in [0x11, 0x29] { p.transfer(&[2, 0, cmd, 0]); }
        p.transfer(&[2, 0, 0x3a, 0, 0x55]);
        let pattern = |x: usize, y: usize| (x as u16).wrapping_mul(157) ^ (y as u16 * 73) ^ 0xf800;
        for chunk in 0..20 {
            p.transfer(&[2, 0, 0x2a, 0]);
            p.transfer(&[0, 0]);
            p.transfer(&[0, 171]);
            p.transfer(&[0x32, 0, if chunk == 0 { 0x2c } else { 0x3c }, 0]);
            let mut dma = Vec::new();
            for x in chunk*32..chunk*32+32 {
                for y in (0..172).rev() { dma.extend(pattern(x, y).to_be_bytes()); }
            }
            p.transfer(&dma);
        }
        assert_eq!((p.ram.frames, p.ram.pixels_written), (1, 110080));
        let out = p.landscape();
        for (i, &v) in out.iter().enumerate() { assert_eq!(v, pattern(i % 640, i / 640), "pixel {i}"); }
    }

    #[test]
    fn opaque_pixels_window_and_state() {
        let mut p = Axs15231b::new(120);
        p.transfer(&[2, 0, 0x3a, 0, 0x55]);
        p.transfer(&[2, 0, 0x2a, 0, 0, 2, 0, 3]);
        p.transfer(&[2, 0, 0x2b, 0, 0, 1, 0, 2]);
        p.transfer(&[0x32, 0, 0x2c, 0]);
        p.transfer(&[2, 0, 1, 0, 0xf8]);
        p.transfer(&[0x32, 0, 0x3c, 0, 0, 0, 31]);
        assert_eq!(&p.ram.gram[174..176], &[0x200, 0x100]);
        assert_eq!(&p.ram.gram[346..348], &[0xf800, 31]);
        let i = 169*640+2;
        assert_eq!(p.landscape()[i], 0);
        for cmd in [0x11, 0x29] { p.transfer(&[2, 0, cmd, 0]); }
        assert_eq!(p.landscape()[i], 0xf800);
        p.transfer(&[2, 0, 0x36, 0, 8]);
        assert_eq!(p.landscape()[i], 31);
        p.transfer(&[2, 0, 0x21, 0]);
        assert_eq!(p.landscape()[i], !31);
        p.transfer(&[2, 0, 0x28, 0]);
        assert_eq!(p.landscape()[i], 0);
    }

    #[test]
    fn tear_edges_and_reset() {
        let mut p = Axs15231b::new(240_000_000);
        p.transfer(&[2, 0, 0x35, 0, 0]);
        p.advance_to(36_000_000);
        let edges = p.take_edges();
        assert_eq!(edges.len(), 18);
        for (i, e) in edges.iter().enumerate() {
            assert_eq!((e.cycle, e.pin, e.level), ((i as u64 + 1)*2_000_000, 21, i%2 == 0));
        }
        for cmd in [0x34, 1] {
            p.transfer(&[2, 0, cmd, 0]);
            assert_eq!(p.next_deadline(), None);
            p.transfer(&[2, 0, 0x35, 0, 0]);
        }
        p.reset();
        assert!(p.ram.sleeping && !p.ram.on && p.next_deadline().is_none());
    }
}
