# Chapter 18 Distributed Orchestration & Fencing-Token Laboratory (`ch18/distributed_coord_lab`)

## Learning objectives

- Run two distinct networked loopback HTTP services (`CoordinatorServer` and `ReceiverServer`) backed by independent SQLite stores.
- Prove why distributed leases alone are unsafe under worker GC pauses or clock skew, and how receiver-enforced monotonic **fencing tokens** block stale overwrites with HTTP `409`.
- Combine fencing tokens with optimistic concurrency control, idempotent deduplication, distributed budget admission control (`429`), partition-dropped-reply reconciliation and quorum intersection bounds ($R + W > N$, $W > N/2$).

## Execution

```bash
python3 -m unittest -v test_distributed_coord
```

## Limitations

- Uses real TCP loopback sockets (`127.0.0.1`) and two separate SQLite databases on one host rather than a multi-node Raft/etcd cluster across physical hosts; quorum mathematics are verified programmatically while consensus replication is treated architecturally.
