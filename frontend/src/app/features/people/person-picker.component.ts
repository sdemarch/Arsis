import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { Subject, catchError, debounceTime, distinctUntilChanged, of, switchMap, tap } from 'rxjs';

import { PeopleService, Person } from './people.service';

let nextPickerId = 0;

/**
 * Searchable dropdown of active people: type part of a name, then pick with the
 * mouse or with the arrow keys and Enter. Emits the chosen person and clears.
 */
@Component({
  selector: 'arsis-person-picker',
  template: `
    <div class="picker">
      <input
        type="search"
        role="combobox"
        autocomplete="off"
        aria-autocomplete="list"
        [attr.aria-label]="placeholder()"
        [attr.aria-expanded]="open()"
        [attr.aria-controls]="listId"
        [attr.aria-activedescendant]="activeIndex() >= 0 ? listId + '-' + activeIndex() : null"
        [placeholder]="placeholder()"
        [disabled]="disabled()"
        [value]="query()"
        (input)="onInput($any($event.target).value)"
        (keydown)="onKeydown($event)"
        (focus)="focused.set(true)"
        (blur)="focused.set(false)"
      />
      @if (open()) {
        <ul class="picker__menu" role="listbox" [id]="listId">
          @if (loading() && !results().length) {
            <li class="picker__status">Ricerca…</li>
          } @else {
            @for (person of results(); track person.id; let index = $index) {
              <li
                role="option"
                [id]="listId + '-' + index"
                [attr.aria-selected]="index === activeIndex()"
                [class.is-active]="index === activeIndex()"
                (mousedown)="$event.preventDefault(); choose(person)"
                (mouseenter)="activeIndex.set(index)"
              >
                <span class="picker__name">{{ person.last_name }} {{ person.first_name }}</span>
                @if (person.email) { <small>{{ person.email }}</small> }
              </li>
            } @empty {
              <li class="picker__status">Nessuna persona trovata</li>
            }
          }
        </ul>
      }
    </div>
  `,
  styles: `
    :host { display: block; }
    .picker { position: relative; }
    input { background: var(--bg-surface); border: var(--border-thin) solid var(--border-default); border-radius: var(--radius-md); color: var(--text-primary); font: inherit; min-height: 42px; padding: var(--sp-3); width: 100%; }
    input:focus { border-color: var(--color-accent); outline: none; }
    .picker__menu { background: var(--bg-surface); border: var(--border-thin) solid var(--border-default); border-radius: var(--radius-md); box-shadow: var(--shadow-md); left: 0; list-style: none; margin: 0; max-height: 280px; overflow-y: auto; padding: var(--sp-2); position: absolute; right: 0; top: calc(100% + var(--sp-1)); z-index: 20; }
    li[role='option'] { border-radius: var(--radius-sm); cursor: pointer; display: grid; gap: 2px; padding: var(--sp-2) var(--sp-3); }
    li.is-active { background: var(--bg-raised); }
    .picker__name { color: var(--text-primary); font-size: var(--text-sm); }
    small, .picker__status { color: var(--text-secondary); font-size: var(--text-xs); }
    .picker__status { padding: var(--sp-2) var(--sp-3); }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PersonPickerComponent {
  readonly placeholder = input('Cerca una persona…');
  /** People that must not be offered, e.g. the person being edited. */
  readonly exclude = input<readonly number[]>([]);
  /** Offer only people currently holding this role, e.g. 'student'. */
  readonly role = input<string | undefined>(undefined);
  readonly disabled = input(false);
  readonly picked = output<Person>();

  protected readonly listId = `person-picker-${nextPickerId++}`;
  protected readonly query = signal('');
  protected readonly focused = signal(false);
  protected readonly loading = signal(false);
  protected readonly activeIndex = signal(-1);
  private readonly found = signal<Person[]>([]);
  protected readonly results = computed(() => {
    const excluded = new Set(this.exclude());
    return this.found().filter((person) => !person.archived_at && !excluded.has(person.id));
  });
  protected readonly open = computed(() => this.focused() && this.query().trim().length >= 2);

  private readonly searches = new Subject<string>();
  private readonly people = inject(PeopleService);

  constructor() {
    this.searches
      .pipe(
        debounceTime(200),
        distinctUntilChanged(),
        tap(() => this.loading.set(true)),
        switchMap((query) => (query.length < 2 ? of<Person[]>([]) : this.people.searchPeople(query, this.role()).pipe(catchError(() => of<Person[]>([]))))),
        takeUntilDestroyed(inject(DestroyRef)),
      )
      .subscribe((people) => {
        this.found.set(people);
        this.loading.set(false);
        this.activeIndex.set(this.results().length ? 0 : -1);
      });
  }

  protected onInput(value: string): void {
    this.query.set(value);
    this.searches.next(value.trim());
  }

  protected onKeydown(event: KeyboardEvent): void {
    const count = this.results().length;
    if (event.key === 'ArrowDown' && count) {
      event.preventDefault();
      this.activeIndex.update((index) => (index + 1) % count);
    } else if (event.key === 'ArrowUp' && count) {
      event.preventDefault();
      this.activeIndex.update((index) => (index <= 0 ? count - 1 : index - 1));
    } else if (event.key === 'Enter') {
      event.preventDefault(); // never submit the surrounding form
      const person = this.results()[this.activeIndex()];
      if (this.open() && person) this.choose(person);
    } else if (event.key === 'Escape' && this.query()) {
      event.preventDefault();
      this.onInput('');
    }
  }

  protected choose(person: Person): void {
    this.picked.emit(person);
    this.onInput('');
    this.found.set([]);
    this.activeIndex.set(-1);
  }
}
