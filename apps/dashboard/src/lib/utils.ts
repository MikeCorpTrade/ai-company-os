import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

// TEMPORAIRE (preuve d'échec TS-006) : erreur de type volontaire.
export const typeErrorProbe: number = "pas un nombre";
