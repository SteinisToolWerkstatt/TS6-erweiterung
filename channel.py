"""TeamSpeak Remote Apps channel membership, keyed by connection and client."""
from dataclasses import dataclass, field


def clean(text):
    text = "".join(" " if ord(c) < 32 or ord(c) == 127 or c in "[]" else c for c in text).strip()
    return text if len(text.encode("utf-8")) <= 256 else ""


def automatic(nickname):
    name = nickname.strip()
    while name.startswith("["):
        end = name.find("]")
        if end < 0 or end > 25 or not name[end + 1:].strip():
            break
        name = name[end + 1:].strip()
    for pos, char in enumerate(name):
        if char in "|/":
            name = name[pos + 1:].strip() or name[:pos].strip()
            break
    if len(name) > 4 and name.startswith("oO") and name.endswith("Oo"):
        name = name[2:-2]
    return clean(name.replace("_", " "))


def ident(value):
    return str(value) if isinstance(value, (int, str)) and str(value) not in ("", "0") else ""


@dataclass
class Person:
    channel: str = ""
    nickname: str = ""
    uid: str = ""

    def update(self, props):
        if isinstance(props, dict):
            if isinstance(props.get("nickname"), str):
                self.nickname = props["nickname"]
            if isinstance(props.get("uniqueIdentifier"), str):
                self.uid = props["uniqueIdentifier"]


@dataclass
class Server:
    own: str = ""
    ready: bool = False
    people: dict = field(default_factory=dict)
    pending: set = field(default_factory=set)
    generation: int = 0

    def channel(self):
        me = self.people.get(self.own)
        return me.channel if me else ""


@dataclass(frozen=True)
class Movement:
    server_id: str
    client_id: str
    person: Person
    departed: bool


class Channels:
    def __init__(self):
        self.servers = {}

    def reset(self):
        self.servers.clear()

    def apply(self, event):
        """Return named arrivals and departures across the listener's channel boundary."""
        kind = event.get("type")
        p = event.get("payload") or {}
        if kind == "auth":
            self.reset()
            for item in p.get("connections") or []:
                sid = ident(item.get("id")) or ident(item.get("connectionId"))
                if not sid:
                    continue
                server = Server(ident(item.get("clientId")), str(item.get("status", 4)) == "4")
                self.servers[sid] = server
                for c in item.get("clientInfos") or []:
                    person = Person(ident(c.get("channelId")))
                    person.update(c.get("properties"))
                    server.people[ident(c.get("id"))] = person
            return
        sid = ident(p.get("connectionId"))
        if not sid and len(self.servers) == 1 and kind in ("clientMoved", "clientPropertiesUpdated"):
            sid = next(iter(self.servers))
        if not sid:
            return
        if kind == "connectStatusChanged":
            if str(p.get("status")) == "0":
                self.servers.pop(sid, None)
                return
            server = self.servers.setdefault(sid, Server())
            own = ident((p.get("info") or {}).get("clientId"))
            if own:
                server.own = own
            server.ready = str(p.get("status")) == "4"
            return
        if kind not in ("clientMoved", "clientPropertiesUpdated"):
            return
        server = self.servers.setdefault(sid, Server())
        cid = ident(p.get("clientId"))
        if not cid:
            return
        person = server.people.setdefault(cid, Person())
        departure = None
        if kind == "clientMoved":
            dest = ident(p.get("newChannelId"))
            before = person.channel
            hidden = str(p.get("visibility")) == "2"
            if (server.ready and cid != server.own and before and before == server.channel()
                    and (dest != before or hidden) and person.nickname):
                # The departure payload may omit or clear both name and identity.
                departure = Movement(sid, cid, Person(before, person.nickname, person.uid), True)
            if not dest or hidden:
                server.people.pop(cid, None)
                server.pending.discard(cid)
                if cid == server.own:
                    server.generation += 1
                    server.pending.clear()
                return departure
            person.update(p.get("properties"))
            person.channel = dest
            if cid == server.own:
                if dest != before:
                    server.generation += 1
                    server.pending.clear()
                return
            if dest != server.channel():
                server.pending.discard(cid)
                return departure
            elif (server.ready and before != dest and ident(p.get("oldChannelId")) != dest):
                server.pending.add(cid)
        else:
            person.update(p.get("properties"))
        if cid in server.pending and person.channel == server.channel() and person.nickname:
            server.pending.discard(cid)
            return Movement(sid, cid, person, False)

    def nearby(self):
        for sid, server in self.servers.items():
            channel = server.channel()
            if channel and server.ready:
                for cid, person in server.people.items():
                    if cid != server.own and person.channel == channel and person.nickname:
                        yield sid, cid, person
