import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { HomeComponent } from './home';
import { API_URL } from '../../services/bubbletea';

it('retries a failed request and resolves catalog IDs', () => {
  TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  const fixture = TestBed.createComponent(HomeComponent);
  const http = TestBed.inject(HttpTestingController);
  const root: HTMLElement = fixture.nativeElement;
  fixture.detectChanges();
  expect(root.textContent).toContain('un minut');
  http.expectOne(API_URL + '/sizes').flush(null, { status: 503, statusText: 'Unavailable' });
  fixture.detectChanges();
  expect(root.querySelector('.error')?.textContent).toContain("No s'ha pogut connectar");
  for (const request of http.match(() => true)) {
    expect(request.cancelled).toBe(true);
  }
  root.querySelector<HTMLButtonElement>('.error + button')!.click();
  fixture.detectChanges();
  expect(root.querySelector('.error')).toBeNull();

  const drink = {
    id: 36, name: 'Jalea de Hierba', categoryId: 10, allergenIds: [1, 6],
    prices: [{ sizeId: 7, price: '4.50' }]
  };
  http.expectOne(API_URL + '/bubble-teas').flush([drink]);
  http.expectOne(API_URL + '/categories').flush([{ id: 10, name: 'Fruit Tea' }, { id: 2, name: 'Té' }]);
  http.expectOne(API_URL + '/sizes').flush([{ id: 7, code: 'M' }]);
  http.expectOne(API_URL + '/bubble-teas/random').flush(drink);
  http.expectOne(API_URL + '/toppings').flush([]);
  fixture.detectChanges();
  expect(root.querySelector('.random-name')?.textContent).toBe(drink.name);
  expect(root.querySelector('.random-tipo')?.textContent).toBe('Fruit Tea');
  expect(Array.from(root.querySelectorAll('.stat-n'), el => el.textContent)).toEqual(['1', '2', '0', '10']);
  expect(root.querySelectorAll('.ep')).toHaveLength(10);
  expect(root.querySelector('.preu')?.textContent).toBe('M — 4.50€');
  http.verify();
});
