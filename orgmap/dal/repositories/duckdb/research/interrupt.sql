INSERT INTO agent_interrupts VALUES ($actor,$number,$item,$ticket)
ON CONFLICT(actor) DO UPDATE SET ticket=excluded.ticket, item=excluded.item;
