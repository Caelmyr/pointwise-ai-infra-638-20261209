"""Campaign state machine: ticket book, audit revisions and slate settlement."""
from ..stream import MAX_COLS, identifier, integer
from ..numeric import Audit, blocks, combine, fits, project, vector
from .book import Ticket, TicketBook
from .selection import choose_slate


class Campaign:
    def __init__(self, label, width, limit_q, rows):
        self.label = identifier(label)
        self.width = integer(width, 1, MAX_COLS)
        self.limit = integer(limit_q, 0, 1 << 48)
        self.rows = Audit.parse(rows, self.width)
        self.revision = 0
        self.book = TicketBook()
        self.blocked = False

    @property
    def staged(self):
        return self.book.active

    @property
    def claimed(self):
        return self.book.claimed

    def _current(self):
        # Each active record carries its ticket's ordered projection under the
        # audit currently installed; linearity makes their sum the exact
        # projection of the whole staged slate.
        return combine((record[1] for record in self.staged.values()), len(self.rows))

    def offer(self, ticket, worker, blocks_value):
        name, owner = identifier(ticket), identifier(worker)
        terms = blocks(blocks_value, self.width)
        self.book.check_new(name)
        proposed = Ticket(owner, vector(self.width, terms))
        projected = project(proposed.weights, self.rows)
        issued = False
        if not self.blocked and self.book.has_room():
            # Admission checks the WHOLE resulting slate, not just the new
            # adapter's individual projection.
            current = self._current()
            candidate = tuple(base + extra for base, extra in zip(current, projected))
            if fits(candidate, self.limit):
                issued = True
        if issued:
            self.book.issue(name, (proposed, projected))
        return {'ticket': name, 'issued': issued, 'alone_q': projected, 'revision': self.revision}

    def take(self, ticket, worker):
        name, owner = identifier(ticket), identifier(worker)
        ticket = self.book.take(name, owner, blocked=self.blocked)
        return {'ticket': name, 'worker': owner, 'weights_q': ticket.weights, 'revision': self.revision}

    def refresh(self, rows):
        # Parsing happens before any state change, so an invalid cohort is
        # rejected atomically and the previous revision keeps serving.
        revised = Audit.parse(rows, self.width)
        projections = revised.project_batch(
            (name, item.weights) for name, (item, _old) in self.staged.items())
        updated = {name: (item, projections[name])
                   for name, (item, _old) in self.staged.items()}
        # before_q is the ORIGINAL pre-revision slate under the new audit.
        before = combine((column for _item, column in updated.values()), len(revised))
        self.rows = revised
        self.book.revise(updated)
        self.revision += 1
        withdrawn = self._settle()
        return {'revision': self.revision, 'before_q': before, 'withdrawn': withdrawn,
                'staged': list(self.staged), 'claimed': sorted(self.claimed), 'blocked': self.blocked}

    def _settle(self):
        """Pick the compliant maximal slate for the newly installed audit."""
        entries = [(name, record[1]) for name, record in self.book.active.items()]
        kept, blocked = choose_slate(entries, self.book.claimed, self.limit)
        self.blocked = blocked
        if blocked:
            # No compliant combination contains all taken tickets: keep every
            # ticket and wait for a later legal audit to recover.
            return []
        kept_names = set(kept)
        withdrawn = [name for name in self.book.active if name not in kept_names]
        if withdrawn:
            self.book.withdraw(withdrawn)
        return withdrawn

    def predict(self):
        return {'revision': self.revision, 'blocked': self.blocked, 'scores_q': None if self.blocked else
                self.rows.name_scores(self._current())}

    def end(self):
        return {'label': self.label, 'revision': self.revision, **self.book.counters(), 'blocked': self.blocked}
