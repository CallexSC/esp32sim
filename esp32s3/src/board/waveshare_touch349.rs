//! Waveshare ESP32-S3-Touch-LCD-3.49 Rev1.1. Wiring and assumptions in
//! .docs/WAVESHARE_TOUCH349_HARDWARE.md.
use crate::i2c::{I2cDevice, ImuMotion, Qmi8658, Tca9554};
use esp_soc::board::{BoardEdge, BoardModel, PowerInput};
use esp_soc::devices::axs15231b::Axs15231b;
use esp_soc::devices::pcf85063::{Pcf85063, Pcf85063Shared, Pcf85063State, PCF85063_ADDRESS};
use std::sync::{Arc, Mutex, atomic::{AtomicU64, AtomicU8, Ordering}};

// Low byte bits are high outputs. Preserve a reset pulse until the next
// board advance even when both I2C writes precede an SPI transaction.
#[derive(Default)]
struct Outputs { driven: AtomicU8, reset: AtomicU8 }

struct Expander(Tca9554, Arc<Outputs>);

impl I2cDevice for Expander {
    fn start(&mut self, read: bool) -> bool { self.0.start(read) }
    fn read(&mut self) -> u8 { self.0.read() }
    fn write(&mut self, b: u8) -> bool {
        let ack = self.0.write(b);
        let [_, latch, _, inputs] = self.0.regs;
        self.1.driven.store(latch & !inputs, Ordering::Relaxed);
        if (latch | inputs) & 0x20 == 0 { self.1.reset.store(3, Ordering::Relaxed); }
        else { self.1.reset.fetch_and(1, Ordering::Relaxed); }
        ack
    }
}

const REQUEST: [u8; 11] = [0xb5, 0xab, 0xa5, 0x5a, 0, 0, 0, 14, 0, 0, 0];
type Contact = Arc<Mutex<Option<(u16, u16)>>>;

#[derive(Default)]
struct AxsTouch {
    contact: Contact,
    reports: Arc<AtomicU64>,
    request: usize,
    response: [u8; 32],
    index: usize,
}

impl I2cDevice for AxsTouch {
    fn start(&mut self, read: bool) -> bool {
        if !read { self.request = 0; return true; }
        if self.request != REQUEST.len() { return false; }
        self.request = 0;
        self.index = 0;
        self.response.fill(0);
        if let Some((x, y)) = *self.contact.lock().unwrap() {
            self.response[1] = 1;
            self.response[2..4].copy_from_slice(&(639 - x).to_be_bytes());
            self.response[4..6].copy_from_slice(&(171 - y).to_be_bytes());
            self.reports.fetch_add(1, Ordering::Relaxed);
        }
        true
    }
    fn write(&mut self, b: u8) -> bool {
        if REQUEST.get(self.request) != Some(&b) { self.request = 0; return false; }
        self.request += 1;
        true
    }
    fn read(&mut self) -> u8 {
        let b = self.response.get(self.index).copied().unwrap_or(0xff);
        self.index = self.index.saturating_add(1);
        b
    }
    fn stop(&mut self) { self.request = 0; }
}

pub struct WaveshareTouch349 {
    panel: Axs15231b,
    contact: Contact,
    reports: Arc<AtomicU64>,
    imu: Arc<ImuMotion>,
    rtc: Pcf85063Shared,
    key: bool,
    keys: Vec<BoardEdge>,
    transfers: u64,
    outputs: Arc<Outputs>,
}

impl Default for WaveshareTouch349 {
    fn default() -> Self {
        let imu: Arc<ImuMotion> = Default::default();
        let hz = crate::periph::CPU_HZ;
        Self { panel: Axs15231b::new(hz), contact: Default::default(), reports: Default::default(),
               rtc: Pcf85063State::shared(imu.clone(), hz), imu, key: false, keys: Vec::new(), transfers: 0,
               outputs: Default::default() }
    }
}

impl BoardModel for WaveshareTouch349 {
    fn name(&self) -> &'static str { "waveshare-touch-lcd-3.49" }
    fn spi_transfer(&mut self, host: u8, tx: &[u8], rx_len: usize) -> Vec<u8> {
        if host == 3 {
            self.transfers += 1;
            self.sync_reset();
            if self.outputs.reset.load(Ordering::Relaxed) == 0 { self.panel.transfer(tx); }
        }
        vec![0xff; rx_len]
    }
    fn i2c_devices(&mut self) -> Vec<(u8, u8, Box<dyn I2cDevice>)> {
        vec![
            (0, 0x20, Box::new(Expander(Tca9554::register_ram_stub(), self.outputs.clone()))),
            (0, PCF85063_ADDRESS, Box::new(Pcf85063::new(self.rtc.clone()))),
            (0, 0x6b, Box::new(Qmi8658::new(self.imu.clone()).with_reset_and_ctrl9().stationary())),
            (1, 0x3b, Box::new(AxsTouch { contact: self.contact.clone(), reports: self.reports.clone(), ..Default::default() })),
        ]
    }
    fn pcf85063(&self) -> Option<Pcf85063Shared> { Some(self.rtc.clone()) }
    fn set_rtc_epoch(&mut self, seconds: u64) -> bool { self.rtc.lock().unwrap().set_epoch(seconds) }
    fn display(&self) -> Option<(u32, u32, Vec<u16>, u64)> { Some((640, 172, self.panel.landscape(), self.display_version())) }
    fn gram(&self) -> Option<(Vec<u16>, usize, usize)> { Some((self.panel.ram.gram.clone(), 172, 640)) }
    fn display_version(&self) -> u64 { self.panel.ram.pixels_written + self.panel.ram.state_changes }
    fn display_frames(&self) -> u64 { self.panel.ram.frames }
    fn input_levels(&self) -> Vec<(u8, bool)> { vec![(0, true), (16, !self.key), (21, self.panel.level)] }
    fn named_pin(&self, name: &str) -> Option<u8> { match name { "boot" => Some(0), "pwr" => Some(16), _ => None } }
    fn power_input(&mut self, cycle: u64, input: PowerInput) -> bool {
        let PowerInput::Key(down) = input else { return false };
        if self.key != down {
            self.keys.push(BoardEdge { cycle, pin: 16, level: !down });
            self.key = down;
        }
        true
    }
    fn touch(&mut self, x: u16, y: u16, down: bool) {
        *self.contact.lock().unwrap() = down.then_some((x.min(639), y.min(171)));
    }
    fn next_deadline(&self) -> Option<u64> { self.panel.next_deadline() }
    fn advance_to(&mut self, cycle: u64) {
        self.sync_reset();
        self.imu.cycle.store(cycle, Ordering::Relaxed);
        self.panel.advance_to(cycle);
    }
    fn take_edges(&mut self) -> Vec<BoardEdge> {
        let mut edges = self.panel.take_edges();
        if !self.keys.is_empty() { edges.append(&mut self.keys); edges.sort_by_key(|e| e.cycle); }
        edges
    }
    fn report(&self) -> String {
        let p = &self.panel.ram;
        format!("[touch349] spi3={} ramwr={} pixels={} on={} sleeping={} te={} contact_reports={} exio_high={:#04x}",
                self.transfers, p.frames, p.pixels_written, p.on, p.sleeping, self.next_deadline().is_some(),
                self.reports.load(Ordering::Relaxed), self.outputs.driven.load(Ordering::Relaxed))
    }
}

impl WaveshareTouch349 {
    fn sync_reset(&mut self) {
        // Bit 0 records an unconsumed assertion, bit 1 a held reset.
        if self.outputs.reset.load(Ordering::Relaxed) & 1 != 0 {
            self.outputs.reset.fetch_and(2, Ordering::Relaxed);
            self.panel.reset();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn report(d: &mut dyn I2cDevice) -> Option<(u16, u16)> {
        assert!(d.start(false));
        for b in REQUEST { assert!(d.write(b)); }
        assert!(d.start(true));
        let r: [u8; 32] = std::array::from_fn(|_| d.read());
        assert_eq!(d.read(), 0xff);
        d.stop();
        assert_eq!(&r[6..], &[0; 26]);
        if r[1] == 0 { return None; }
        assert_eq!(r[1], 1);
        Some((639 - u16::from_be_bytes([r[2], r[3]]), 171 - u16::from_be_bytes([r[4], r[5]])))
    }

    #[test]
    fn touch349_buses_and_held_drag() {
        let mut b = crate::board::make_board("waveshare-touch-lcd-3.49").unwrap();
        let mut devices = b.i2c_devices();
        assert_eq!(devices.iter().map(|d| (d.0, d.1)).collect::<Vec<_>>(), [(0, 0x20), (0, 0x51), (0, 0x6b), (1, 0x3b)]);
        let t = devices[3].2.as_mut();
        assert!(t.start(false) && !t.write(0) && !t.start(true));
        assert_eq!(report(t), None);
        for (x, y) in [(0, 0), (639, 0), (639, 171), (0, 171), (320, 86), (495, 86), (495, 14)] {
            b.touch(x, y, true);
            for _ in 0..2 { assert_eq!(report(t), Some((x, y))); }
        }
        b.touch(0, 0, false);
        assert_eq!(report(t), None);
    }

    fn write(d: &mut dyn I2cDevice, bytes: &[u8]) {
        assert!(d.start(false));
        for &v in bytes { assert!(d.write(v)); }
        d.stop();
    }

    #[test]
    fn touch349_expander_reset_and_buttons() {
        let mut b = WaveshareTouch349::default();
        assert_eq!(b.named_pin("boot"), Some(0));
        assert_eq!(b.named_pin("pwr"), Some(16));
        assert_eq!(b.input_levels(), [(0, true), (16, true), (21, false)]);
        for down in [true, false] {
            assert!(b.power_input(1, PowerInput::Key(down)));
            let e = b.take_edges();
            assert_eq!((e[0].pin, e[0].level), (16, !down));
        }
        let mut devices = b.i2c_devices();
        let d = devices[0].2.as_mut();
        b.spi_transfer(3, &[2, 0, 0x35, 0, 0], 0);
        write(d, &[1, 0x42]);
        write(d, &[3, 0x1d]);
        b.advance_to(2);
        assert_eq!(b.next_deadline(), None);
        assert_eq!(b.outputs.driven.load(Ordering::Relaxed), 0x42);
        b.spi_transfer(3, &[2, 0, 0x29, 0], 0);
        assert!(!b.panel.ram.on);
        write(d, &[1, 0x62]);
        b.spi_transfer(3, &[2, 0, 0x29, 0], 0);
        assert!(b.panel.ram.on);
        let imu = devices[2].2.as_mut();
        write(imu, &[0]);
        assert!(imu.start(true));
        assert_eq!(imu.read(), 5);
        for reg in [[0x60, 0xb0], [2, 0x40], [3, 3], [6, 0], [8, 1]] { write(imu, &reg); }
        write(imu, &[0x35]);
        assert!(imu.start(true));
        assert_eq!(std::array::from_fn(|_| imu.read()), [0, 0, 0, 0, 0, 64]);
        let rtc = devices[1].2.as_mut();
        write(rtc, &[4, 0x59, 0x59, 0x23, 0x28, 3, 2, 0x24]);
        b.advance_to(crate::periph::CPU_HZ + 2);
        write(rtc, &[4]);
        assert!(rtc.start(true));
        assert_eq!(std::array::from_fn(|_| rtc.read()), [0, 0, 0, 0x29, 4, 2, 0x24]);
    }
}
