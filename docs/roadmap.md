# Under consideration

Nothing here is scheduled. Each item ships only if it passes the check named with it. Open an [issue](https://github.com/davidleitw/fdem/issues) to tell us which one matters to you.

- **Fewer blanks without more invented values,** mostly on filled US government forms and receipt identifiers, by training on more real documents of those kinds. The held-back half is already published, so a new model would be judged on the development half and on new documents, published with it.
- **Flag blanks worth a second look.** Mark an empty field when the model gave a low probability to leaving it empty. On the development half, when the model was made to answer at its own blanks, most fields the document does state came out right; forcing an answer at every blank also fills about 260 unstated fields. So the flag ships only if a threshold separates the two.
- **Checks across fields.** Rules in the request, such as `subtotal + tax == total` or `invoice_date <= due_date`. Failed rules are reported; answers are not changed.
- **Batches with one field list.** `extract_many(fields, documents)` in the library: one request first to fill the cache, then the rest in parallel.
- **Whole PDFs.** Each page extracted, then merged: a value found on one page is kept, values that differ across pages become a conflict, and table rows are joined in page order. This needs a multi-page test set first; the benchmark has single pages only.
- **Pydantic and JSON Schema fields.** A schema maps onto the existing field types, with lists of objects as table rows. Deeper nesting and choice types are refused with an error, since the models were not trained on them.
- **Answer agreement.** Sample several answers in one request and keep a value only when most agree. It ships only if it lowers wrong answers on the development half without losing many right ones.
- **A Mac build** with MLX, if a 4-bit 4B keeps its benchmark results. It would get its own published scores.
