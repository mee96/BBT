import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { BubbleteaService } from './bubbletea';

it('requests public v1 resources with GET', () => {
  TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  const api = TestBed.inject(BubbleteaService);
  const http = TestBed.inject(HttpTestingController);
  api.getDrinks().subscribe();
  api.getRandomDrink().subscribe();
  api.getCategories().subscribe();
  api.getAllergens().subscribe();
  api.getSizes().subscribe();
  api.getToppings().subscribe();

  for (const path of ['bubble-teas', 'bubble-teas/random', 'categories', 'allergens', 'sizes', 'toppings']) {
    http.expectOne({ method: 'GET', url: 'https://bbt-760x.onrender.com/v1/' + path }).flush(
      path.endsWith('random') ? { id: 36 } : []
    );
  }
  http.verify();
});
