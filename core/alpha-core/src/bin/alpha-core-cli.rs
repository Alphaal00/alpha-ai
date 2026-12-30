use std::io::{self, BufRead};

fn main() {
    if std::env::args().any(|arg| arg == "--version" || arg == "-V") {
        println!("ALPHA CORE {}", alpha_core::CORE_VERSION);
        return;
    }

    let stdin = io::stdin();
    for line in stdin.lock().lines() {
        match line {
            Ok(input) => println!("{}", alpha_core::process_text(&input)),
            Err(error) => {
                eprintln!("Input error: {error}");
                std::process::exit(1);
            }
        }
    }
}
