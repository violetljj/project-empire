pub struct Readback {
    buffer: wgpu::Buffer,
    width: u32,
    height: u32,
    stride: u32,
    bgra: bool,
}
fn mapped(device: &wgpu::Device, buffer: &wgpu::Buffer) -> Result<Vec<u8>, String> {
    let (done, pending) = std::sync::mpsc::channel();
    buffer.slice(..).map_async(wgpu::MapMode::Read, move |r| {
        let _ = done.send(r);
    });
    device.poll(wgpu::Maintain::Wait);
    pending
        .recv()
        .map_err(|e| e.to_string())?
        .map_err(|e| e.to_string())?;
    let bytes = buffer.slice(..).get_mapped_range().to_vec();
    buffer.unmap();
    Ok(bytes)
}
impl Readback {
    pub fn encode(
        device: &wgpu::Device,
        encoder: &mut wgpu::CommandEncoder,
        tex: &wgpu::Texture,
    ) -> Self {
        let (width, height) = (tex.width(), tex.height());
        let align = wgpu::COPY_BYTES_PER_ROW_ALIGNMENT;
        let stride = (width * 4).div_ceil(align) * align;
        let buffer = device.create_buffer(&wgpu::BufferDescriptor {
            label: Some("screenshot readback"),
            size: stride as u64 * height as u64,
            usage: wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ,
            mapped_at_creation: false,
        });
        encoder.copy_texture_to_buffer(
            tex.as_image_copy(),
            wgpu::TexelCopyBufferInfo {
                buffer: &buffer,
                layout: wgpu::TexelCopyBufferLayout {
                    offset: 0,
                    bytes_per_row: Some(stride),
                    rows_per_image: Some(height),
                },
            },
            wgpu::Extent3d {
                width,
                height,
                depth_or_array_layers: 1,
            },
        );
        let bgra = matches!(
            tex.format(),
            wgpu::TextureFormat::Bgra8Unorm | wgpu::TextureFormat::Bgra8UnormSrgb
        );
        Self {
            buffer,
            width,
            height,
            stride,
            bgra,
        }
    }
    pub fn read(self, device: &wgpu::Device) -> Result<Vec<u8>, String> {
        let data = mapped(device, &self.buffer)?;
        let mut out = Vec::with_capacity(self.width as usize * self.height as usize * 4);
        for row in data.chunks_exact(self.stride as usize) {
            out.extend_from_slice(&row[..self.width as usize * 4]);
        }
        if self.bgra {
            for px in out.chunks_exact_mut(4) {
                px.swap(0, 2);
            }
        }
        Ok(out)
    }
}
pub struct Timestamp {
    set: wgpu::QuerySet,
    resolved: wgpu::Buffer,
    readback: wgpu::Buffer,
}
impl Timestamp {
    pub fn new(device: &wgpu::Device) -> Self {
        let set = device.create_query_set(&wgpu::QuerySetDescriptor {
            label: Some("capture GPU timestamps"),
            ty: wgpu::QueryType::Timestamp,
            count: 2,
        });
        let make = |usage| {
            device.create_buffer(&wgpu::BufferDescriptor {
                label: None,
                size: 16,
                usage,
                mapped_at_creation: false,
            })
        };
        Self {
            set,
            resolved: make(wgpu::BufferUsages::QUERY_RESOLVE | wgpu::BufferUsages::COPY_SRC),
            readback: make(wgpu::BufferUsages::COPY_DST | wgpu::BufferUsages::MAP_READ),
        }
    }
    pub fn writes(&self, start: bool, end: bool) -> wgpu::RenderPassTimestampWrites<'_> {
        wgpu::RenderPassTimestampWrites {
            query_set: &self.set,
            beginning_of_pass_write_index: start.then_some(0),
            end_of_pass_write_index: end.then_some(1),
        }
    }
    pub fn resolve(&self, encoder: &mut wgpu::CommandEncoder) {
        encoder.resolve_query_set(&self.set, 0..2, &self.resolved, 0);
        encoder.copy_buffer_to_buffer(&self.resolved, 0, &self.readback, 0, 16);
    }
    pub fn read(&self, device: &wgpu::Device, queue: &wgpu::Queue) -> Result<Option<f64>, String> {
        let b = mapped(device, &self.readback)?;
        let start = u64::from_le_bytes(b[..8].try_into().unwrap());
        let end = u64::from_le_bytes(b[8..16].try_into().unwrap());
        Ok(end
            .checked_sub(start)
            .filter(|&d| d > 0)
            .map(|d| d as f64 * queue.get_timestamp_period() as f64 / 1e6))
    }
}
