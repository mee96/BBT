import { Component, inject, OnInit, signal } from '@angular/core';
import { Router } from '@angular/router';
import { forkJoin } from 'rxjs';
import { API_URL, BubbleteaService, BubbleTea } from '../../services/bubbletea';

@Component({
  selector: 'app-home',
  templateUrl: './home.html',
  styleUrl: './home.scss'
})
export class HomeComponent implements OnInit {
  private readonly api = inject(BubbleteaService);
  private readonly router = inject(Router);
  readonly drinksUrl = API_URL + '/bubble-teas';
  readonly state = signal<'loading' | 'ready' | 'error'>('loading');
  counts?: { drinks: number; categories: number; toppings: number };
  categoryNames = new Map<number, string>();
  sizeCodes = new Map<number, string>();
  bebidaRandom?: BubbleTea;
  tabActiu = 'js';

  ngOnInit() { this.load(); }

  explorarBegudes() {
    this.router.navigate(['/bebidas']);
  }

  copiarUrl() {
    navigator.clipboard.writeText(this.drinksUrl);
  }

  load() {
    this.state.set('loading');
    const random = this.api.getRandomDrink();
    const error = () => this.state.set('error');
    const show = (drink: BubbleTea) => {
      this.bebidaRandom = drink;
      this.state.set('ready');
    };

    if (this.counts) {
      random.subscribe({ next: show, error });
      return;
    }

    forkJoin({
      random,
      drinks: this.api.getDrinks(),
      categories: this.api.getCategories(),
      toppings: this.api.getToppings(),
      sizes: this.api.getSizes()
    }).subscribe({
      next: ({ random, drinks, categories, toppings, sizes }) => {
        this.counts = {
          drinks: drinks.length, categories: categories.length, toppings: toppings.length
        };
        this.categoryNames = new Map(categories.map(c => [c.id, c.name]));
        this.sizeCodes = new Map(sizes.map(s => [s.id, s.code]));
        show(random);
      },
      error
    });
  }
}
