import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { forkJoin } from 'rxjs';
import { BubbleteaService, BubbleTea, Category } from '../../services/bubbletea';

@Component({
  selector: 'app-bebidas',
  templateUrl: './bebidas.html',
  styleUrl: './bebidas.scss'
})
export class BebidasComponent implements OnInit {
  private readonly api = inject(BubbleteaService);
  private readonly red = new Set(['Frutal', 'Probiótico', 'Especiales', 'Té', 'Fruit Tea']);
  private readonly drinks = signal<BubbleTea[]>([]);
  readonly filter = signal<number | null>(null);
  readonly bebidas = computed(() => {
    const id = this.filter();
    return id === null ? this.drinks() : this.drinks().filter(d => d.categoryId === id);
  });
  readonly state = signal<'loading' | 'ready' | 'error'>('loading');
  categories: Category[] = [];
  categoryNames = new Map<number, string>();
  allergenNames = new Map<number, string>();
  sizeCodes = new Map<number, string>();

  ngOnInit() { this.load(); }

  load() {
    this.state.set('loading');
    forkJoin({
      drinks: this.api.getDrinks(),
      categories: this.api.getCategories(),
      allergens: this.api.getAllergens(),
      sizes: this.api.getSizes()
    }).subscribe({
      next: ({ drinks, categories, allergens, sizes }) => {
        this.categories = categories;
        this.categoryNames = new Map(categories.map(c => [c.id, c.name]));
        this.allergenNames = new Map(allergens.map(a => [a.id, a.name]));
        this.sizeCodes = new Map(sizes.map(s => [s.id, s.code]));
        this.drinks.set(drinks);
        this.state.set('ready');
      },
      error: () => this.state.set('error')
    });
  }

  getImatge(categoryId: number) {
    return this.red.has(this.categoryNames.get(categoryId) ?? '')
      ? 'assets/bbt-red.png' : 'assets/bbt-lila.png';
  }
}
