// Limites para MongoDB. Rode no servidor; `db` é o Db do driver oficial `mongodb`.
// Índice, uma vez: db.collection("seg_limites").createIndex({ expiraEm: 1 }, { expireAfterSeconds: 0 })

async function repetirSeDuplicado(fn) {
  // dois upserts simultâneos da mesma chave: um pode receber E11000, e repetir resolve
  for (let i = 0; ; i++) {
    try { return await fn(); } catch (e) { if (e.code !== 11000 || i >= 5) throw e; }
  }
}

/** true = pode prosseguir. */
async function consumirLimite(db, chave, maximo, segundos) {
  if (typeof chave !== "string" || !(maximo >= 1) || !(segundos >= 1)) throw new Error("parametros invalidos");
  const janela = Math.floor(Date.now() / 1000 / segundos) * segundos;
  const _id = `${chave}|${janela}`;
  const d = await repetirSeDuplicado(() => db.collection("seg_limites").findOneAndUpdate(
    { _id }, { $inc: { total: 1 }, $setOnInsert: { expiraEm: new Date((janela + segundos) * 1000) } },
    { upsert: true, returnDocument: "after" }));
  return (d.value ?? d).total <= maximo;   // drivers antigos devolvem { value }
}

/** Soma `qtd` se couber no teto. Teto de documentos: use na mesma transação da inserção. */
async function reservarCota(db, escopo, qtd, maximo) {
  if (typeof escopo !== "string" || !(qtd >= 1)) throw new Error("parametros invalidos");
  const c = db.collection("seg_cotas");
  await repetirSeDuplicado(() => c.updateOne({ _id: escopo }, { $setOnInsert: { usado: 0 } }, { upsert: true }));
  const r = await c.updateOne({ _id: escopo, usado: { $lte: maximo - qtd } }, { $inc: { usado: qtd } });
  return r.modifiedCount === 1;
}

if (typeof module !== "undefined") module.exports = { consumirLimite, reservarCota };
