use empire_contracts::generated::{
    MarketPrices, ResourceBundle, ResourceType, SimCommandMarketTradeAction,
};

use super::resources::resource_mut;

pub const BASE_MARKET_PRICES: MarketPrices = MarketPrices {
    food: 100,
    wood: 100,
    stone: 130,
};
const MARKET_STEP: i32 = 3;

fn guild_quote(base: i32, price: i32) -> i32 {
    price + (base - price).clamp(-15, 15)
}

pub fn effective_market_prices(prices: &MarketPrices, guild: bool) -> MarketPrices {
    if guild {
        MarketPrices {
            food: guild_quote(BASE_MARKET_PRICES.food, prices.food),
            wood: guild_quote(BASE_MARKET_PRICES.wood, prices.wood),
            stone: guild_quote(BASE_MARKET_PRICES.stone, prices.stone),
        }
    } else {
        prices.clone()
    }
}

#[derive(Clone, Copy)]
pub struct MarketFee {
    pub basis_points: i32,
    pub guild: bool,
    pub guild_buyback: bool,
}

/// One settled order. Both quantities are signed from this seat's point
/// of view. A buyback cap is a price difference, not a higher tax rate.
#[derive(Clone, Debug, serde::Serialize)]
pub struct MarketFill {
    pub resource: ResourceType,
    pub action: SimCommandMarketTradeAction,
    pub requested: i32,
    pub units: i32,
    pub gold: i32,
    pub tax: i32,
    pub spread: i32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub reason: Option<&'static str>,
}

impl MarketFill {
    pub(super) fn new(
        resource: ResourceType,
        action: SimCommandMarketTradeAction,
        requested: i32,
    ) -> Self {
        Self {
            resource,
            action,
            requested,
            units: 0,
            gold: 0,
            tax: 0,
            spread: 0,
            reason: None,
        }
    }
}

pub fn exchange_market(
    stock: &mut ResourceBundle,
    prices: &mut MarketPrices,
    ty: ResourceType,
    action: SimCommandMarketTradeAction,
    amount: i32,
    fee: MarketFee,
) -> MarketFill {
    let mut fill = MarketFill::new(ty, action, amount);
    if amount <= 0 || amount % 100 != 0 {
        fill.reason = Some("lot");
        return fill;
    }
    let (market, base) = match ty {
        ResourceType::Food => (&mut prices.food, BASE_MARKET_PRICES.food),
        ResourceType::Wood => (&mut prices.wood, BASE_MARKET_PRICES.wood),
        ResourceType::Stone => (&mut prices.stone, BASE_MARKET_PRICES.stone),
        ResourceType::Gold => {
            fill.reason = Some("goods");
            return fill;
        }
    };
    for _ in 0..amount / 100 {
        let quote = if fee.guild {
            guild_quote(base, *market)
        } else {
            *market
        };
        match action {
            SimCommandMarketTradeAction::Buy => {
                if stock.gold < quote {
                    fill.reason = Some("gold");
                    break;
                }
                stock.gold -= quote;
                *resource_mut(stock, ty) += 100;
                fill.units += 100;
                fill.gold -= quote;
                *market = (*market + MARKET_STEP).min(300);
            }
            SimCommandMarketTradeAction::Sell => {
                let resource = resource_mut(stock, ty);
                if *resource < 100 {
                    fill.reason = Some("stock");
                    break;
                }
                *resource -= 100;
                let next = (*market - MARKET_STEP).max(20);
                let buyback = if fee.guild || fee.guild_buyback {
                    next.min(guild_quote(base, next))
                } else {
                    next
                };
                let after_tax = (quote * (10_000 - fee.basis_points)).div_euclid(10_000);
                let paid = buyback.min(after_tax);
                stock.gold += paid;
                fill.units -= 100;
                fill.gold += paid;
                fill.tax += quote - after_tax;
                fill.spread += after_tax - paid;
                *market = next;
            }
        }
    }
    fill
}
