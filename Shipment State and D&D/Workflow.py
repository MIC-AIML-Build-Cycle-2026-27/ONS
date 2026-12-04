from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy
from activities import MilestoneEvent

#assign milestones to a number to tell comes first
MILESTONE_ORDER = {
    "GATE_IN": 1, 
    "DEPARTURE": 2, 
    "CLEARANCE": 3, 
    "GATE_OUT": 4, 
    "EMPTY_RETURN": 5
}

@workflow.defn
class ShipmentLifecycleWorkflow:
    def __init__(self):
        self.current_milestone = None
        self.milestones = {}
        self.pending_events = []
        self.seen_event_ids = set()

    @workflow.signal
    async def ingest_milestone(self, event: MilestoneEvent):
        #Ignore if already seen this event
        if event.event_id in self.seen_event_ids:
            return
            
        self.seen_event_ids.add(event.event_id)
        self.pending_events.append(event)

    @workflow.run
    async def run(self, container_id: str):
        #Simple retry rules if the database goes down
        retry = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            maximum_interval=timedelta(minutes=1),
            maximum_attempts=5
        )

        while self.current_milestone != "EMPTY_RETURN":
            #Wait for event to arrive
            await workflow.wait_condition(lambda: len(self.pending_events) > 0)

            #Process all events in the queue
            while len(self.pending_events) > 0:
                event = self.pending_events.pop(0)
                
                # Save timestamp
                self.milestones[event.milestone] = event.occurred_at_iso

                #Check if the new event push forward
                new_stage_number = MILESTONE_ORDER[event.milestone]
                
                if self.current_milestone is None:
                    self.current_milestone = event.milestone
                else:
                    current_stage_number = MILESTONE_ORDER[self.current_milestone]
                    if new_stage_number > current_stage_number:
                        self.current_milestone = event.milestone

                # Run database activity
                await workflow.execute_activity(
                    "evaluate_dd_and_audit", 
                    args=[event, self.current_milestone, self.milestones], 
                    start_to_close_timeout=timedelta(seconds=15),
                    retry_policy=retry
                )

        return f"DONE: {container_id}"