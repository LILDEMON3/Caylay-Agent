SELECT actor, item, ticket FROM agent_interrupts WHERE round <= $max_round ORDER BY actor;
