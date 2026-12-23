export const API_BASE_URL =
  (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");

export const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME || "Twiggy Genie";

export const AUTH_TOKEN_STORAGE_KEY = "twiggy_genie_bearer_token";

export const SUPPORTED_CITIES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
  "Pune",
] as const;

export const CUISINES = [
  "South Indian",
  "North Indian",
  "Biryani",
  "Chinese",
  "Street Food",
  "Healthy",
  "Seafood",
  "Desserts",
] as const;

export const DIETARY_OPTIONS = [
  { value: "veg", label: "Vegetarian", description: "Pure vegetarian dishes only" },
  { value: "jain", label: "Jain", description: "Strict Jain-friendly kitchen choices" },
  { value: "eggetarian", label: "Eggetarian", description: "Vegetarian plus egg dishes" },
  { value: "nonveg", label: "Non-Vegetarian", description: "All cuisines including meat & seafood" },
] as const;

export const COMMON_ALLERGENS = [
  "peanut",
  "tree_nut",
  "dairy",
  "gluten",
  "soy",
  "sesame",
  "shellfish",
  "egg",
  "mustard",
] as const;

export const HIGH_VALUE_THRESHOLD_INR = 2000;

export const STARTER_PROMPTS = [
  "Find something delicious under ₹300",
  "Recommend Jain-friendly restaurants nearby",
  "I want something spicy tonight",
  "Find highly rated vegetarian food in my city",
] as const;
