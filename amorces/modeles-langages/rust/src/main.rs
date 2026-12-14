// Point de départ : remplace ce programme par ton code.
fn addition(a: i32, b: i32) -> i32 {
    a + b
}

fn main() {
    println!("{}", addition(2, 3));
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn additionne() {
        assert_eq!(addition(2, 3), 5);
    }
}
