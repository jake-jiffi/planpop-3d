import { Inngest } from 'inngest';

export const inngest = new Inngest({
  id: 'planpop-3d',
  eventKey: process.env.INNGEST_EVENT_KEY,
});
