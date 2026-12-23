const EXACT_DISH_IMAGE_MAP: Record<string, string> = {
  "aloo paratha": "/images/dishes/aloo-paratha.jpg",
  "bhel puri": "/images/dishes/bhel-puri.jpg",
  "butter chicken": "/images/dishes/butter-chicken.jpg",
  "chettinad chicken": "/images/dishes/chettinad-chicken.jpg",
  "chicken kathi roll": "/images/dishes/chicken-kathi-roll.jpg",
  "chilli paneer": "/images/dishes/chilli-paneer.jpg",
  "chocolate brownie": "/images/dishes/chocolate-brownie.jpg",
  "chole bhature": "/images/dishes/chole-bhature.jpg",
  "crab masala": "/images/dishes/crab-masala.jpg",
  dabeli: "/images/dishes/dabeli.jpg",
  "dal makhani": "/images/dishes/dal-makhani.jpg",
  "egg biryani": "/images/dishes/egg-biryani.jpg",
  "egg fried rice": "/images/dishes/egg-fried-rice.jpg",
  "fish fry": "/images/dishes/fish-fry.jpg",
  "fruit custard": "/images/dishes/fruit-custard.jpg",
  "grilled chicken bowl": "/images/dishes/grilled-chicken-bowl.jpg",
  "gulab jamun": "/images/dishes/gulab-jamun.jpg",
  "hyderabadi chicken biryani": "/images/dishes/hyderabadi-chicken-biryani.jpg",
  "idli sambar": "/images/dishes/idli-sambar.jpg",
  "jeera rice": "/images/dishes/jeera-rice.jpg",
  "kadai paneer": "/images/dishes/kadai-paneer.jpg",
  "kung pao chicken": "/images/dishes/kung-pao-chicken.jpg",
  "lemon rice": "/images/dishes/lemon-rice.jpg",
  "masala dosa": "/images/dishes/masala-dosa.jpg",
  "medu vada": "/images/dishes/medu-vada.jpg",
  "millet khichdi": "/images/dishes/millet-khichdi.jpg",
  "mutton biryani": "/images/dishes/mutton-biryani.jpg",
  "mysore masala dosa": "/images/dishes/mysore-masala-dosa.jpg",
  "paneer biryani": "/images/dishes/paneer-biryani.jpg",
  "paneer butter masala": "/images/dishes/paneer-butter-masala.jpg",
  "paneer tikka salad": "/images/dishes/paneer-tikka-salad.jpg",
  "pani puri": "/images/dishes/pani-puri.jpg",
  "pav bhaji": "/images/dishes/pav-bhaji.jpg",
  "peanut chikki": "/images/dishes/peanut-chikki.jpg",
  "prawn curry": "/images/dishes/prawn-curry.jpg",
  "quinoa salad": "/images/dishes/quinoa-salad.jpg",
  rasmalai: "/images/dishes/rasmalai.jpg",
  "rava upma": "/images/dishes/rava-upma.jpg",
  "rogan josh": "/images/dishes/rogan-josh.jpg",
  "schezwan fried rice": "/images/dishes/schezwan-fried-rice.jpg",
  "sprouts chaat": "/images/dishes/sprouts-chaat.jpg",
  "vada pav": "/images/dishes/vada-pav.jpg",
  "veg dum biryani": "/images/dishes/veg-dum-biryani.jpg",
  "veg hakka noodles": "/images/dishes/veg-hakka-noodles.jpg",
  "veg manchurian": "/images/dishes/veg-manchurian.jpg",
  "veg thali (coastal)": "/images/dishes/veg-thali-coastal.jpg",
};

const CUISINE_IMAGE_MAP: Record<string, string> = {
  "south indian": "/images/dishes/masala-dosa.jpg",
  "north indian": "/images/cuisines/north-indian.jpg",
  biryani: "/images/cuisines/biryani.jpg",
  chinese: "/images/cuisines/chinese.jpg",
  "street food": "/images/dishes/pani-puri.jpg",
  healthy: "/images/dishes/quinoa-salad.jpg",
  seafood: "/images/dishes/prawn-curry.jpg",
  desserts: "/images/dishes/rasmalai.jpg",
};

export const FALLBACK_PLATE_IMAGE = "/images/dishes/plate-fallback.svg";

export function normalizeBaseDishName(dishName: string): string {
  return dishName
    .trim()
    .replace(/\s*\((?:Special|Combo|Regular|Large)\)\s*$/i, "")
    .trim()
    .toLowerCase();
}

export function resolveFoodImage(dishName?: string | null, cuisine?: string | null): string {
  if (dishName) {
    const baseKey = normalizeBaseDishName(dishName);
    if (EXACT_DISH_IMAGE_MAP[baseKey]) {
      return EXACT_DISH_IMAGE_MAP[baseKey];
    }
    for (const [key, src] of Object.entries(EXACT_DISH_IMAGE_MAP)) {
      if (baseKey.includes(key)) {
        return src;
      }
    }
  }

  const normalizedCuisine = (cuisine || "").trim().toLowerCase();
  if (normalizedCuisine && CUISINE_IMAGE_MAP[normalizedCuisine]) {
    return CUISINE_IMAGE_MAP[normalizedCuisine];
  }

  return FALLBACK_PLATE_IMAGE;
}
