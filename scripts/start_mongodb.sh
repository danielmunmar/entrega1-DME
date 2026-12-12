#!/usr/bin/env bash
# Inicia tres miembros locales del replica set. Ejecutar en el host Linux.
set -euo pipefail

for port in 27017 27018 27019; do
  name="vivetumunicipio-mongo-$port"
  if podman container exists "$name"; then
    podman start "$name" >/dev/null
  else
    podman run -d --name "$name" --network host \
      --volume "$name:/data/db" docker.io/library/mongo:8.0 \
      mongod --replSet vivetumunicipio --bind_ip 127.0.0.1 --port "$port" >/dev/null
  fi
done

for port in 27017 27018 27019; do
  name="vivetumunicipio-mongo-$port"
  for attempt in {1..30}; do
    if podman exec "$name" mongosh --quiet --port "$port" --eval 'db.adminCommand({ping: 1})' >/dev/null 2>&1; then
      break
    fi
    if [[ "$attempt" == 30 ]]; then
      printf 'MongoDB no responde en el puerto %s\n' "$port" >&2
      exit 1
    fi
    sleep 1
  done
done

podman exec vivetumunicipio-mongo-27017 mongosh --quiet --eval '
  try {
    db.adminCommand({replSetGetStatus: 1});
    print("Replica set ya configurado.");
  } catch (error) {
    if (error.code !== 94) throw error;
    const config = {
      _id: "vivetumunicipio",
      members: [27017, 27018, 27019].map((port, i) => ({_id: i, host: "localhost:" + port}))
    };
    const result = rs.initiate(config);
    if (!result.ok) quit(1);
    print("Replica set configurado.");
  }
'

uri='mongodb://localhost:27017,localhost:27018,localhost:27019/?replicaSet=vivetumunicipio&serverSelectionTimeoutMS=1000'
for attempt in {1..30}; do
  if podman exec vivetumunicipio-mongo-27017 mongosh --quiet "$uri" \
    --eval 'if (!db.hello().isWritablePrimary) quit(1)' >/dev/null 2>&1; then
    exit 0
  fi
  sleep 1
done
printf 'El replica set no ha elegido un primario.\n' >&2
exit 1
