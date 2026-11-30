use empire_contracts::generated::{ResourceBundle, ResourceType};

pub fn contains(stock: &ResourceBundle, cost: &ResourceBundle) -> bool {
    stock.food >= cost.food
        && stock.wood >= cost.wood
        && stock.gold >= cost.gold
        && stock.stone >= cost.stone
}

pub fn spend(stock: &mut ResourceBundle, cost: &ResourceBundle) {
    stock.food -= cost.food;
    stock.wood -= cost.wood;
    stock.gold -= cost.gold;
    stock.stone -= cost.stone;
}

pub fn credit(stock: &mut ResourceBundle, amount: &ResourceBundle) {
    stock.food += amount.food;
    stock.wood += amount.wood;
    stock.gold += amount.gold;
    stock.stone += amount.stone;
}

pub fn resource_mut(stock: &mut ResourceBundle, ty: ResourceType) -> &mut i32 {
    match ty {
        ResourceType::Food => &mut stock.food,
        ResourceType::Wood => &mut stock.wood,
        ResourceType::Gold => &mut stock.gold,
        ResourceType::Stone => &mut stock.stone,
    }
}

pub fn resource_name(ty: ResourceType) -> &'static str {
    match ty {
        ResourceType::Food => "food",
        ResourceType::Wood => "wood",
        ResourceType::Gold => "gold",
        ResourceType::Stone => "stone",
    }
}
