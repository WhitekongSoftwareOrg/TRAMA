//! Formato compartido por los dos lectores. El texto fuente queda en el catálogo.
#[cfg(feature = "gtk-reference")]
use gtk::prelude::*;
use pulldown_cmark::{Event, Options, Parser, Tag, TagEnd};
use ratatui::prelude::*;

pub fn render(source: &str) -> Text<'static> {
    let mut lines = vec![];
    let mut spans = Vec::new();
    let mut style = Style::default();
    let mut stack = vec![];
    let mut lists = Vec::new();
    let mut finish = |spans: &mut Vec<Span<'static>>| {
        lines.push(Line::from(std::mem::take(spans)));
    };
    for event in Parser::new_ext(
        source,
        Options::ENABLE_TASKLISTS | Options::ENABLE_STRIKETHROUGH,
    ) {
        match event {
            Event::Start(tag) => {
                stack.push(style);
                match tag {
                    Tag::Heading { .. } => style = style.bold().cyan(),
                    Tag::Strong => style = style.bold(),
                    Tag::Emphasis => style = style.italic(),
                    Tag::Strikethrough => style = style.crossed_out(),
                    Tag::Link { .. } => style = style.underlined(),
                    Tag::CodeBlock(_) => style = style.green(),
                    Tag::List(start) => lists.push(start),
                    Tag::Item => {
                        if !spans.is_empty() {
                            finish(&mut spans)
                        }
                        let indent = "  ".repeat(lists.len().saturating_sub(1));
                        let mark = if let Some(Some(n)) = lists.last_mut() {
                            let mark = format!("{n}. ");
                            *n = n.saturating_add(1);
                            mark
                        } else {
                            "• ".into()
                        };
                        spans.push(Span::raw(indent + &mark));
                    }
                    _ => (),
                }
            }
            Event::End(tag) => {
                style = stack.pop().unwrap_or_default();
                if matches!(tag, TagEnd::List(_)) {
                    lists.pop();
                }
                if matches!(
                    tag,
                    TagEnd::Paragraph
                        | TagEnd::Heading(_)
                        | TagEnd::Item
                        | TagEnd::CodeBlock
                        | TagEnd::List(_)
                ) {
                    if !spans.is_empty() {
                        finish(&mut spans)
                    }
                    if lists.is_empty() {
                        finish(&mut spans)
                    }
                }
            }
            Event::Text(s) | Event::Html(s) | Event::InlineHtml(s) => {
                for (i, line) in s.split('\n').enumerate() {
                    if i > 0 {
                        finish(&mut spans)
                    }
                    if !line.is_empty() {
                        spans.push(Span::styled(line.to_string(), style))
                    }
                }
            }
            Event::Code(code) => spans.push(Span::styled(code.into_string(), style.green())),
            Event::TaskListMarker(done) => {
                spans.push(Span::raw(if done { "☑ " } else { "☐ " }))
            }
            Event::SoftBreak | Event::HardBreak => finish(&mut spans),
            Event::Rule => {
                spans.push(Span::raw("────────"));
                finish(&mut spans)
            }
            _ => (),
        }
    }
    if !spans.is_empty() {
        finish(&mut spans)
    }
    while lines.last().is_some_and(|line| line.spans.is_empty()) {
        lines.pop();
    }
    Text::from(lines)
}

#[cfg(feature = "gtk-reference")]
pub fn display(view: &gtk::TextView, source: &str) {
    let buffer = gtk::TextBuffer::new(None);
    let bold = gtk::TextTag::builder().weight(700).build();
    let heading = gtk::TextTag::builder().scale(1.25).build();
    let emphasis = gtk::TextTag::builder()
        .style(gtk::pango::Style::Italic)
        .build();
    let code = gtk::TextTag::builder().family("monospace").build();
    let link = gtk::TextTag::builder()
        .underline(gtk::pango::Underline::Single)
        .build();
    let strike = gtk::TextTag::builder().strikethrough(true).build();
    for tag in [&bold, &heading, &emphasis, &code, &link, &strike] {
        buffer.tag_table().add(tag);
    }
    let mut end = buffer.end_iter();
    for (i, line) in render(source).lines.iter().enumerate() {
        if i > 0 {
            buffer.insert(&mut end, "\n")
        }
        for span in &line.spans {
            let mut tags = vec![];
            for (modifier, tag) in [
                (Modifier::BOLD, &bold),
                (Modifier::ITALIC, &emphasis),
                (Modifier::UNDERLINED, &link),
                (Modifier::CROSSED_OUT, &strike),
            ] {
                if span.style.add_modifier.contains(modifier) {
                    tags.push(tag)
                }
            }
            match span.style.fg {
                Some(Color::Cyan) => tags.push(&heading),
                Some(Color::Green) => tags.push(&code),
                _ => (),
            }
            buffer.insert_with_tags(&mut end, &span.content.replace('\0', "�"), &tags);
        }
    }
    view.set_buffer(Some(&buffer));
}

#[test]
fn markdown() {
    let text = render("# Reservas\n\n- **Fecha**\n\n```\n  **literal**\n  # ejemplo\n```");
    assert_eq!(text.lines[0].to_string(), "Reservas");
    assert!(
        text.lines[0].spans[0]
            .style
            .add_modifier
            .contains(Modifier::BOLD)
    );
    let item = text
        .lines
        .iter()
        .find(|line| line.to_string() == "• Fecha")
        .unwrap();
    assert!(item.spans[1].style.add_modifier.contains(Modifier::BOLD));
    assert!(text.to_string().contains("  **literal**\n  # ejemplo"));
}
