use std::{env, fs, path::PathBuf};

fn main() {
    println!("cargo:rerun-if-changed=web/client.rs");
    let output = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("client.wasm");
    let status = std::process::Command::new(env::var_os("RUSTC").unwrap())
        .args([
            "--edition=2024",
            "--target=wasm32-unknown-unknown",
            "--crate-type=cdylib",
            "-Copt-level=s",
            "-Cstrip=symbols",
            "web/client.rs",
            "-o",
        ])
        .arg(output)
        .status()
        .expect("rustc");
    assert!(
        status.success(),
        "Comprueba el destino con rustup target add wasm32-unknown-unknown"
    );
    let dir = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../panel/scenes");
    println!("cargo:rerun-if-changed={}", dir.display());
    let mut assets = fs::read_dir(dir)
        .unwrap()
        .map(|item| item.unwrap().path())
        .filter(|path| path.extension().is_some_and(|ext| ext == "gz"))
        .collect::<Vec<_>>();
    assets.sort();
    let mut index = String::from("&[\n");
    for path in assets {
        let name = path
            .file_stem()
            .unwrap()
            .to_str()
            .unwrap()
            .replace('-', " ");
        index.push_str(&format!("({name:?},include_bytes!({path:?}) as &[u8]),\n"));
    }
    index.push(']');
    fs::write(
        PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("scenes.rs"),
        index,
    )
    .unwrap();
}
