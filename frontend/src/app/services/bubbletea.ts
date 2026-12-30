import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';

export const API_URL = 'https://bbt-760x.onrender.com/v1';

export interface BubbleTea {
  id: number;
  name: string;
  description: string | null;
  categoryId: number;
  isHotAvailable: boolean;
  isVegan: boolean;
  hasCaffeine: boolean;
  imageUrl: string | null;
  allergenIds: number[];
  prices: { sizeId: number; price: string }[];
}

interface NamedResource {
  id: number;
  name: string;
}

export interface Category extends NamedResource { nameZh: string | null }
export type Allergen = NamedResource;
export interface Size extends NamedResource { code: string }
export interface Topping extends NamedResource { extraPrice: string }

@Injectable({ providedIn: 'root' })
export class BubbleteaService {
  private readonly http = inject(HttpClient);

  private get<T>(path: string) {
    return this.http.get<T>(`${API_URL}/${path}`, { timeout: 90000 });
  }

  getDrinks() { return this.get<BubbleTea[]>('bubble-teas'); }
  getRandomDrink() { return this.get<BubbleTea>('bubble-teas/random'); }
  getCategories() { return this.get<Category[]>('categories'); }
  getAllergens() { return this.get<Allergen[]>('allergens'); }
  getSizes() { return this.get<Size[]>('sizes'); }
  getToppings() { return this.get<Topping[]>('toppings'); }
}
