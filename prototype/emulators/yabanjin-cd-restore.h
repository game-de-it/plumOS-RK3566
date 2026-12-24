/* Older states saved the previous selector for Get Then Delete. Recover
 * only if the recorded range cannot fit there and fits exactly one other
 * partition. Keep valid selectors even when several partitions are large.
 * No training counters exist for this load-only compatibility helper. */
static __attribute__((noinline, no_profile_instrument_function)) void Cs2RestoreSelector(void)
{
   unsigned first = Cs2Area->datatranssectpos;
   unsigned count = Cs2Area->datasectstotrans;
   unsigned candidate = MAX_SELECTORS, matches = 0;

   if (Cs2Area->datatranstype != CDB_DATATRANSTYPE_GETDELSECTOR)
      return;

   for (unsigned i = 0; i < MAX_SELECTORS; ++i)
   {
      const partition_struct *p = &Cs2Area->partition[i];
      if (!count || p->numblocks > MAX_BLOCKS || first + count > p->numblocks)
         continue;
      unsigned j = first;
      while (j < first + count && p->blocknum[j] < MAX_BLOCKS && p->block[j])
         ++j;
      if (j != first + count)
         continue;
      if (i == Cs2Area->datatranspartitionnum)
         return;
      candidate = i;
      ++matches;
   }

   /* An invalid selector cancels the transfer in Cs2LoadState. */
   Cs2Area->datatranspartitionnum = matches == 1 ? (u8)candidate : 0xFF;
}
