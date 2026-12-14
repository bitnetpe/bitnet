use super::{
    server::{Ripple, EVENT_PROXY},
    win_linux::{create_font_face, draw_text},
    Cursor, CustomEvent, DrawStroke,
};
use hbb_common::{anyhow::anyhow, log, ResultType};
use softbuffer::{Context, Surface};
use std::{collections::HashMap, num::NonZeroU32, sync::Arc, time::Instant};
use tao::{
    dpi::{PhysicalPosition, PhysicalSize},
    event::{Event, WindowEvent},
    event_loop::{ControlFlow, EventLoopBuilder},
    platform::windows::WindowBuilderExtWindows,
    window::WindowBuilder,
};
use tiny_skia::{Color, FillRule, Paint, PathBuilder, PixmapMut, Stroke, Transform};

pub(super) fn create_event_loop() -> ResultType<()> {
    let face = match create_font_face() {
        Ok(face) => Some(face),
        Err(err) => {
            log::error!("Failed to create font face: {}", err);
            None
        }
    };

    let event_loop = EventLoopBuilder::<(String, CustomEvent)>::with_user_event().build();
    let mut window_builder = WindowBuilder::new()
        .with_title("RustDesk whiteboard")
        .with_transparent(true)
        .with_always_on_top(true)
        .with_skip_taskbar(true)
        .with_decorations(false);

    let mut final_size = None;
    let mut origin = (0f32, 0f32); // Portun: los trazos llegan en coordenadas de pantalla
    if let Ok((x, y, w, h)) = super::server::get_displays_rect() {
        origin = (x as f32, y as f32);
        if w > 0 && h > 0 {
            final_size = Some(PhysicalSize::new(w, h));
            window_builder = window_builder
                .with_position(PhysicalPosition::new(x, y))
                .with_inner_size(PhysicalSize::new(1, 1));
        } else {
            window_builder =
                window_builder.with_fullscreen(Some(tao::window::Fullscreen::Borderless(None)));
        }
    } else {
        window_builder =
            window_builder.with_fullscreen(Some(tao::window::Fullscreen::Borderless(None)));
    }

    let window = Arc::new(window_builder.build::<(String, CustomEvent)>(&event_loop)?);
    window.set_ignore_cursor_events(true)?;

    let context = Context::new(window.clone()).map_err(|e| {
        log::error!("Failed to create context: {}", e);
        anyhow!(e.to_string())
    })?;
    let mut surface = Surface::new(&context, window.clone()).map_err(|e| {
        log::error!("Failed to create surface: {}", e);
        anyhow!(e.to_string())
    })?;

    let proxy = event_loop.create_proxy();
    EVENT_PROXY.write().unwrap().replace(proxy);
    let _call_on_ret = crate::common::SimpleCallOnReturn {
        b: true,
        f: Box::new(move || {
            let _ = EVENT_PROXY.write().unwrap().take();
        }),
    };

    let mut ripples: Vec<Ripple> = Vec::new();
    let mut last_cursors: HashMap<String, Cursor> = HashMap::new();
    let mut strokes: HashMap<String, std::collections::BTreeMap<u32, DrawStroke>> = HashMap::new();
    let mut labels: std::collections::BTreeMap<String, String> = Default::default(); // Portun: grabación
    let mut resized = final_size.is_none();

    event_loop.run(move |event, _, control_flow| {
        *control_flow = ControlFlow::Poll;

        match event {
            Event::WindowEvent { event, .. } => match event {
                WindowEvent::CloseRequested => {
                    *control_flow = ControlFlow::Exit;
                }
                _ => {}
            },
            Event::RedrawRequested(_) => {
                if !resized {
                    if let Some(size) = final_size.take() {
                        window.set_inner_size(size);
                    }
                    resized = true;
                    return;
                }

                let (width, height) = {
                    let size = window.inner_size();
                    (size.width, size.height)
                };

                let (Some(width), Some(height)) = (NonZeroU32::new(width), NonZeroU32::new(height))
                else {
                    return;
                };
                if let Err(e) = surface.resize(width, height) {
                    log::error!("Failed to resize surface: {}", e);
                    return;
                }

                let mut buffer = match surface.buffer_mut() {
                    Ok(buf) => buf,
                    Err(e) => {
                        log::error!("Failed to get buffer: {}", e);
                        return;
                    }
                };
                let Some(mut pixmap) = PixmapMut::from_bytes(
                    bytemuck::cast_slice_mut(&mut buffer),
                    width.get(),
                    height.get(),
                ) else {
                    log::error!("Failed to create pixmap from buffer");
                    return;
                };
                pixmap.fill(Color::TRANSPARENT);

                Ripple::retain_active(&mut ripples);
                for ripple in &ripples {
                    let (radius, alpha) = ripple.get_radius_alpha();

                    let mut ripple_paint = Paint::default();
                    // Note: The real color is bgra here.
                    ripple_paint.set_color_rgba8(64, 64, 255, (alpha * 128.0) as u8);
                    ripple_paint.anti_alias = true;

                    let mut ripple_pb = PathBuilder::new();
                    ripple_pb.push_circle(ripple.x, ripple.y, radius);
                    if let Some(path) = ripple_pb.finish() {
                        pixmap.fill_path(
                            &path,
                            &ripple_paint,
                            FillRule::Winding,
                            Transform::identity(),
                            None,
                        );
                    }
                }

                // Portun: pizarra
                for set in strokes.values() {
                    for s in set.values() {
                        let mut pb = PathBuilder::new();
                        let mut it = s.pts.chunks_exact(2);
                        if let Some(p0) = it.next() {
                            pb.move_to(p0[0] - origin.0, p0[1] - origin.1);
                            let mut n = 0;
                            for p in it {
                                pb.line_to(p[0] - origin.0, p[1] - origin.1);
                                n += 1;
                            }
                            if n == 0 {
                                pb.line_to(p0[0] - origin.0 + 0.5, p0[1] - origin.1);
                            }
                        }
                        if let Some(path) = pb.finish() {
                            let rgba = super::argb_to_rgba(s.argb);
                            let mut paint = Paint::default();
                            // Note: The real color is bgra here.
                            paint.set_color_rgba8(rgba.2, rgba.1, rgba.0, rgba.3);
                            paint.anti_alias = true;
                            let mut st = Stroke::default();
                            st.width = s.width;
                            st.line_cap = tiny_skia::LineCap::Round;
                            st.line_join = tiny_skia::LineJoin::Round;
                            pixmap.stroke_path(&path, &paint, &st, Transform::identity(), None);
                        }
                    }
                }

                // Portun: rótulos de grabación, abajo a la izquierda (encima de la barra de tareas)
                if !labels.is_empty() {
                    // Marco rojo y punto rojo: se ven aunque no cargue ninguna fuente. (El color real es bgra.)
                    let mut red = Paint::default();
                    red.set_color_rgba8(40, 40, 220, 255);
                    red.anti_alias = true;
                    let (w, h) = (width.get() as f32, height.get() as f32);
                    if let Some(rect) = tiny_skia::Rect::from_xywh(2.0, 2.0, w - 4.0, h - 4.0) {
                        let path = PathBuilder::from_rect(rect);
                        let mut st = Stroke::default();
                        st.width = 4.0;
                        pixmap.stroke_path(&path, &red, &st, Transform::identity(), None);
                    }
                    let mut pb = PathBuilder::new();
                    pb.push_circle(w - 28.0, 28.0, 9.0);
                    if let Some(path) = pb.finish() {
                        pixmap.fill_path(&path, &red, FillRule::Winding, Transform::identity(), None);
                    }
                }
                if let Some(face) = face.as_ref() {
                    let mut paint = Paint::default();
                    paint.set_color_rgba8(0, 0, 0, 255);
                    for (i, text) in labels.values().enumerate() {
                        draw_text(
                            &mut pixmap,
                            face,
                            text,
                            16.0,
                            height.get() as f32 - 64.0 - 26.0 * i as f32,
                            &paint,
                            16.0f32,
                        );
                    }
                }

                for cursor in last_cursors.values() {
                    let (x, y) = (cursor.x, cursor.y);
                    let size = 1.5f32;

                    let mut pb = PathBuilder::new();
                    pb.move_to(x, y);
                    pb.line_to(x, y + 16.0 * size);
                    pb.line_to(x + 4.0 * size, y + 13.0 * size);
                    pb.line_to(x + 7.0 * size, y + 20.0 * size);
                    pb.line_to(x + 9.0 * size, y + 19.0 * size);
                    pb.line_to(x + 6.0 * size, y + 12.0 * size);
                    pb.line_to(x + 11.0 * size, y + 12.0 * size);
                    pb.close();

                    if let Some(path) = pb.finish() {
                        let rgba = super::argb_to_rgba(cursor.argb);
                        let mut arrow_paint = Paint::default();
                        // Note: The real color is bgra here.
                        arrow_paint.set_color_rgba8(rgba.2, rgba.1, rgba.0, rgba.3);
                        arrow_paint.anti_alias = true;
                        pixmap.fill_path(
                            &path,
                            &arrow_paint,
                            FillRule::Winding,
                            Transform::identity(),
                            None,
                        );

                        let mut black_paint = Paint::default();
                        black_paint.set_color_rgba8(0, 0, 0, 255);
                        black_paint.anti_alias = true;
                        let mut stroke = Stroke::default();
                        stroke.width = 1.0f32;
                        pixmap.stroke_path(
                            &path,
                            &black_paint,
                            &stroke,
                            Transform::identity(),
                            None,
                        );

                        face.as_ref().map(|face| {
                            draw_text(
                                &mut pixmap,
                                face,
                                &cursor.text,
                                x + 24.0 * size,
                                y + 24.0 * size,
                                &arrow_paint,
                                14.0f32,
                            );
                        });
                    }
                }

                if let Err(e) = buffer.present() {
                    log::error!("Failed to present surface: {}", e);
                    return;
                }
            }
            Event::MainEventsCleared => {
                window.request_redraw();
            }
            Event::UserEvent((k, evt)) => match evt {
                CustomEvent::Cursor(cursor) => {
                    if cursor.btns != 0 {
                        ripples.push(Ripple {
                            x: cursor.x,
                            y: cursor.y,
                            start_time: Instant::now(),
                        });
                    }
                    last_cursors.insert(k, cursor);
                }
                CustomEvent::Exit => {
                    *control_flow = ControlFlow::Exit;
                }
                CustomEvent::Stroke(s) => {
                    strokes.entry(k).or_default().insert(s.id, s);
                }
                CustomEvent::ClearDraw => {
                    strokes.remove(&k);
                }
                CustomEvent::Clear => {
                    strokes.remove(&k);
                    labels.remove(&k);
                }
                CustomEvent::Label(text) => {
                    labels.insert(k, text);
                }
            },
            _ => (),
        }
    });
}
