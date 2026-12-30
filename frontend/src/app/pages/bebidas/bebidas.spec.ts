import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { BebidasComponent } from './bebidas';
import { API_URL } from '../../services/bubbletea';

it('retries a failed request and resolves catalog IDs', () => {
  TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  const fixture = TestBed.createComponent(BebidasComponent);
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
  http.expectOne(API_URL + '/allergens').flush([{ id: 6, name: 'Cacahuetes' }, { id: 1, name: 'Lácteo' }]);
  fixture.detectChanges();
  expect(root.querySelector('.card .tb-title')?.textContent).toBe('Fruit Tea');
  expect(Array.from(root.querySelectorAll('.alerg-tag'), el => el.textContent)).toEqual(['Lácteo', 'Cacahuetes']);
  expect(root.querySelector('.preu')?.textContent).toBe('M — 4.50€');
  root.querySelectorAll<HTMLButtonElement>('.filtre-btn')[2].click();
  fixture.detectChanges();
  expect(root.querySelectorAll('.card')).toHaveLength(0);
  http.verify();
});
