"""
Action Agent - LangGraph-based agent for executing platform actions.

This agent receives structured intents from the Voice Agent and executes
the corresponding actions on the SocialPlate platform.
"""
from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime, timedelta
from enum import Enum
import logging

from langgraph.graph import StateGraph, END
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from ..models.user import User, Friendship
from ..models.venue import Venue
from ..models.booking import Booking
from ..services.streaming import get_streaming_service
from ..services.recommendation import RecommendationEngine
from .booking_agent import BookingAgent
from .recommendation_agent import RecommendationAgent

logger = logging.getLogger(__name__)


class ActionStatus(str, Enum):
    """Action execution status."""
    PENDING = "pending"
    VALIDATING = "validating"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_CONFIRMATION = "needs_confirmation"


class ActionAgentState(TypedDict):
    """State for the action agent graph."""
    # Request info
    session_id: str
    user_id: int
    intent: str
    entities: Dict[str, Any]
    
    # Resolution
    resolved_entities: Dict[str, Any]
    validation_errors: List[str]
    
    # Execution
    action_result: Optional[Dict[str, Any]]
    status: str
    
    # Response
    response_text: str
    needs_confirmation: bool
    confirmation_prompt: Optional[str]
    
    # Database reference
    db_session_id: str


class ActionAgent:
    """
    LangGraph-based agent for executing platform actions.
    
    This agent handles:
    - Entity resolution (names to IDs)
    - Parameter validation
    - Action execution
    - Response formatting
    
    Available actions:
    - make_booking: Create a reservation
    - cancel_booking: Cancel an existing booking
    - get_recommendations: Get venue recommendations
    - find_friends_at_venue: Find friends interested in a venue
    - send_invite: Send a dining invitation
    - check_bookings: Get user's bookings
    """
    
    # Actions that require user confirmation
    CONFIRMATION_REQUIRED = {
        "make_booking",
        "cancel_booking",
        "send_invite",
    }
    
    def __init__(self, db: AsyncSession):
        """
        Initialize the action agent.
        
        Args:
            db: Database session
        """
        self.db = db
        self.streaming = get_streaming_service()
        self.booking_agent = BookingAgent(db)
        self.recommendation_agent = RecommendationAgent(db)
        self.recommendation_engine = RecommendationEngine(db)
        
        # Build the action graph
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph for action execution."""
        workflow = StateGraph(ActionAgentState)
        
        # Add nodes (will be executed by orchestrator)
        workflow.add_node("resolve_entities", self._resolve_entities_node)
        workflow.add_node("validate_parameters", self._validate_parameters_node)
        workflow.add_node("check_confirmation", self._check_confirmation_node)
        workflow.add_node("execute_action", self._execute_action_node)
        workflow.add_node("format_response", self._format_response_node)
        workflow.add_node("handle_error", self._handle_error_node)
        
        # Define edges
        workflow.add_edge("resolve_entities", "validate_parameters")
        workflow.add_conditional_edges(
            "validate_parameters",
            self._validation_router,
            {
                "valid": "check_confirmation",
                "invalid": "handle_error",
            }
        )
        workflow.add_conditional_edges(
            "check_confirmation",
            self._confirmation_router,
            {
                "confirmed": "execute_action",
                "needs_confirmation": "format_response",
            }
        )
        workflow.add_edge("execute_action", "format_response")
        workflow.add_edge("format_response", END)
        workflow.add_edge("handle_error", END)
        
        workflow.set_entry_point("resolve_entities")
        
        return workflow.compile()
    
    async def execute(
        self,
        session_id: str,
        user_id: int,
        intent: str,
        entities: Dict[str, Any],
        confirmed: bool = False
    ) -> Dict[str, Any]:
        """
        Execute an action based on intent and entities.
        
        Args:
            session_id: Voice session ID
            user_id: User making the request
            intent: Classified intent
            entities: Extracted entities
            confirmed: Whether user has confirmed (for actions requiring confirmation)
            
        Returns:
            Action result with response text
        """
        # Initialize state
        state: ActionAgentState = {
            "session_id": session_id,
            "user_id": user_id,
            "intent": intent,
            "entities": entities,
            "resolved_entities": {},
            "validation_errors": [],
            "action_result": None,
            "status": ActionStatus.PENDING.value,
            "response_text": "",
            "needs_confirmation": not confirmed and intent in self.CONFIRMATION_REQUIRED,
            "confirmation_prompt": None,
            "db_session_id": str(id(self.db)),
        }
        
        # Execute graph
        try:
            state = await self._resolve_entities_node(state)
            state = await self._validate_parameters_node(state)
            
            if state["validation_errors"]:
                state = await self._handle_error_node(state)
            elif state["needs_confirmation"]:
                state = await self._check_confirmation_node(state)
                state = await self._format_response_node(state)
            else:
                state = await self._execute_action_node(state)
                state = await self._format_response_node(state)
            
        except Exception as e:
            logger.error(f"Action execution error: {e}")
            state["status"] = ActionStatus.FAILED.value
            state["validation_errors"].append(str(e))
            state = await self._handle_error_node(state)
        
        return {
            "success": state["status"] == ActionStatus.COMPLETED.value,
            "status": state["status"],
            "result": state["action_result"],
            "response_text": state["response_text"],
            "needs_confirmation": state["needs_confirmation"],
            "confirmation_prompt": state["confirmation_prompt"],
            "errors": state["validation_errors"],
        }
    
    async def _resolve_entities_node(self, state: ActionAgentState) -> ActionAgentState:
        """Resolve entity names to IDs."""
        state["status"] = ActionStatus.VALIDATING.value
        resolved = {}
        entities = state["entities"]
        
        # Resolve venue name to ID
        if "venue_name" in entities:
            venue = await self._resolve_venue(entities["venue_name"])
            if venue:
                resolved["venue_id"] = venue.id
                resolved["venue_name"] = venue.name
            else:
                state["validation_errors"].append(
                    f"Could not find venue: {entities['venue_name']}"
                )
        
        # Resolve person name to user ID
        if "person_name" in entities:
            friend = await self._resolve_friend(state["user_id"], entities["person_name"])
            if friend:
                resolved["friend_id"] = friend.id
                resolved["friend_name"] = friend.username
            else:
                state["validation_errors"].append(
                    f"Could not find friend: {entities['person_name']}"
                )
        
        # Pass through other entities
        for key, value in entities.items():
            if key not in ["venue_name", "person_name"]:
                resolved[key] = value
        
        state["resolved_entities"] = resolved
        return state
    
    async def _validate_parameters_node(self, state: ActionAgentState) -> ActionAgentState:
        """Validate required parameters for the action."""
        intent = state["intent"]
        resolved = state["resolved_entities"]
        
        # Define required parameters for each intent
        required = {
            "make_booking": ["venue_id"],
            "cancel_booking": ["booking_id"],
            "send_invite": ["friend_id"],
            "get_directions": ["venue_id"],
        }
        
        required_params = required.get(intent, [])
        
        for param in required_params:
            if param not in resolved:
                # Try to get from context or ask user
                state["validation_errors"].append(
                    f"Missing required parameter: {param}"
                )
        
        return state
    
    async def _check_confirmation_node(self, state: ActionAgentState) -> ActionAgentState:
        """Check if confirmation is needed and build prompt."""
        if state["needs_confirmation"]:
            intent = state["intent"]
            resolved = state["resolved_entities"]
            
            # Build confirmation prompt based on intent
            if intent == "make_booking":
                venue_name = resolved.get("venue_name", "the restaurant")
                party_size = resolved.get("party_size", 2)
                time = resolved.get("date_time", "tonight")
                state["confirmation_prompt"] = (
                    f"I'll book a table for {party_size} at {venue_name} for {time}. "
                    "Should I go ahead and make this reservation?"
                )
            elif intent == "cancel_booking":
                state["confirmation_prompt"] = (
                    "Are you sure you want to cancel this booking?"
                )
            elif intent == "send_invite":
                friend_name = resolved.get("friend_name", "your friend")
                venue_name = resolved.get("venue_name", "the restaurant")
                state["confirmation_prompt"] = (
                    f"I'll send a dining invite to {friend_name} for {venue_name}. "
                    "Should I send it?"
                )
            
            state["status"] = ActionStatus.NEEDS_CONFIRMATION.value
        
        return state
    
    async def _execute_action_node(self, state: ActionAgentState) -> ActionAgentState:
        """Execute the action."""
        state["status"] = ActionStatus.EXECUTING.value
        intent = state["intent"]
        resolved = state["resolved_entities"]
        user_id = state["user_id"]
        
        try:
            if intent == "make_booking":
                result = await self._execute_make_booking(user_id, resolved)
            elif intent == "cancel_booking":
                result = await self._execute_cancel_booking(resolved)
            elif intent == "get_recommendations":
                result = await self._execute_get_recommendations(user_id, resolved)
            elif intent == "find_friends":
                result = await self._execute_find_friends(user_id, resolved)
            elif intent == "send_invite":
                result = await self._execute_send_invite(user_id, resolved)
            elif intent == "check_booking":
                result = await self._execute_check_bookings(user_id)
            elif intent == "check_availability":
                result = await self._execute_check_availability(resolved)
            else:
                result = {"message": "Action not implemented yet"}
            
            state["action_result"] = result
            state["status"] = ActionStatus.COMPLETED.value
            
        except Exception as e:
            logger.error(f"Action execution failed: {e}")
            state["validation_errors"].append(str(e))
            state["status"] = ActionStatus.FAILED.value
        
        return state
    
    async def _format_response_node(self, state: ActionAgentState) -> ActionAgentState:
        """Format the response text."""
        if state["needs_confirmation"]:
            state["response_text"] = state["confirmation_prompt"] or ""
            return state
        
        intent = state["intent"]
        result = state["action_result"]
        
        if state["status"] == ActionStatus.FAILED.value:
            state["response_text"] = "Sorry, I couldn't complete that action. " + \
                "; ".join(state["validation_errors"])
            return state
        
        # Format response based on intent
        if intent == "make_booking":
            if result and result.get("success"):
                code = result.get("confirmation_code", "")
                state["response_text"] = (
                    f"Your reservation is confirmed! "
                    f"Your confirmation code is {code}. "
                    "You'll receive the details shortly."
                )
            else:
                state["response_text"] = "Sorry, I couldn't complete the booking. Please try again."
        
        elif intent == "cancel_booking":
            state["response_text"] = "Your booking has been cancelled."
        
        elif intent == "get_recommendations":
            venues = result.get("venues", [])
            if venues:
                top = venues[0]
                state["response_text"] = (
                    f"I found some great options! The top recommendation is {top.get('name')}, "
                    f"a {top.get('cuisine_type', 'restaurant')} with {top.get('rating', 'excellent')} ratings. "
                    "Would you like me to book a table?"
                )
            else:
                state["response_text"] = (
                    "I couldn't find any venues matching your criteria. "
                    "Would you like to try different preferences?"
                )
        
        elif intent == "find_friends":
            friends = result.get("friends", [])
            if friends:
                names = [f.get("username") for f in friends[:3]]
                state["response_text"] = (
                    f"I found {len(friends)} friends interested! "
                    f"{', '.join(names)} are looking to go out too. "
                    "Would you like me to invite them?"
                )
            else:
                state["response_text"] = (
                    "None of your friends have shown interest in this venue yet. "
                    "Would you like to invite someone?"
                )
        
        elif intent == "send_invite":
            state["response_text"] = (
                f"I've sent the invite to {result.get('friend_name', 'your friend')}. "
                "They'll be notified right away!"
            )
        
        elif intent == "check_booking":
            bookings = result.get("bookings", [])
            if bookings:
                next_booking = bookings[0]
                state["response_text"] = (
                    f"You have {len(bookings)} upcoming booking(s). "
                    f"The next one is at {next_booking.get('venue_name', 'a restaurant')} "
                    f"on {next_booking.get('booking_time', 'soon')}."
                )
            else:
                state["response_text"] = "You don't have any upcoming bookings."
        
        else:
            state["response_text"] = result.get("message", "Done!")
        
        return state
    
    async def _handle_error_node(self, state: ActionAgentState) -> ActionAgentState:
        """Handle errors and format error response."""
        errors = state["validation_errors"]
        
        if "Could not find venue" in str(errors):
            state["response_text"] = (
                "I couldn't find that restaurant. Could you tell me the exact name?"
            )
        elif "Could not find friend" in str(errors):
            state["response_text"] = (
                "I couldn't find that person in your friends list. "
                "Could you check the name?"
            )
        elif "Missing required parameter" in str(errors):
            state["response_text"] = (
                "I need a bit more information to help with that. "
                "Could you be more specific?"
            )
        else:
            state["response_text"] = (
                "Sorry, something went wrong. Could you try again?"
            )
        
        state["status"] = ActionStatus.FAILED.value
        return state
    
    def _validation_router(self, state: ActionAgentState) -> str:
        """Route based on validation result."""
        return "invalid" if state["validation_errors"] else "valid"
    
    def _confirmation_router(self, state: ActionAgentState) -> str:
        """Route based on confirmation need."""
        return "needs_confirmation" if state["needs_confirmation"] else "confirmed"
    
    # Entity resolution helpers
    
    async def _resolve_venue(self, venue_name: str) -> Optional[Venue]:
        """Resolve venue name to venue object (fuzzy match)."""
        # Try exact match first
        query = select(Venue).where(Venue.name.ilike(f"%{venue_name}%")).limit(1)
        result = await self.db.execute(query)
        venue = result.scalar_one_or_none()
        
        if not venue:
            # Try partial match
            words = venue_name.split()
            for word in words:
                if len(word) > 3:
                    query = select(Venue).where(Venue.name.ilike(f"%{word}%")).limit(1)
                    result = await self.db.execute(query)
                    venue = result.scalar_one_or_none()
                    if venue:
                        break
        
        return venue
    
    async def _resolve_friend(self, user_id: int, friend_name: str) -> Optional[User]:
        """Resolve friend name to user object."""
        # Get user's friends
        query = select(Friendship.friend_id).where(Friendship.user_id == user_id)
        result = await self.db.execute(query)
        friend_ids = [r for r in result.scalars().all()]
        
        if not friend_ids:
            return None
        
        # Search among friends
        query = select(User).where(
            User.id.in_(friend_ids),
            User.username.ilike(f"%{friend_name}%")
        ).limit(1)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    # Action execution helpers
    
    async def _execute_make_booking(
        self,
        user_id: int,
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute make booking action."""
        result = await self.booking_agent.create_booking(
            user_id=user_id,
            venue_id=params.get("venue_id"),
            party_size=params.get("party_size", 2),
            preferred_time=params.get("date_time"),
        )
        return result
    
    async def _execute_cancel_booking(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute cancel booking action."""
        booking_id = params.get("booking_id")
        query = select(Booking).where(Booking.id == booking_id)
        result = await self.db.execute(query)
        booking = result.scalar_one_or_none()
        
        if booking:
            booking.status = "cancelled"
            await self.db.commit()
            return {"success": True, "booking_id": booking_id}
        
        return {"success": False, "error": "Booking not found"}
    
    async def _execute_get_recommendations(
        self,
        user_id: int,
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute get recommendations action."""
        filters = {}
        if params.get("cuisine_type"):
            filters["cuisine"] = params["cuisine_type"]
        if params.get("price_range"):
            filters["price_range"] = params["price_range"]
        
        venues = await self.recommendation_engine.get_venue_recommendations(
            user_id=user_id,
            limit=5,
            filters=filters if filters else None
        )
        
        return {"venues": venues}
    
    async def _execute_find_friends(
        self,
        user_id: int,
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute find friends action."""
        venue_id = params.get("venue_id")
        
        if venue_id:
            friends = await self.recommendation_engine.get_users_interested_in_venue(
                venue_id=venue_id,
                exclude_user_id=user_id,
                limit=10
            )
        else:
            friends = await self.recommendation_engine.get_compatible_users(
                user_id=user_id,
                limit=10
            )
        
        return {"friends": friends}
    
    async def _execute_send_invite(
        self,
        user_id: int,
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute send invite action."""
        friend_id = params.get("friend_id")
        friend_name = params.get("friend_name", "friend")
        venue_id = params.get("venue_id")
        
        # Publish invite event
        await self.streaming.publish_event(
            event_type="invite_sent",
            channel="social_interactions",
            payload={
                "inviter_id": user_id,
                "invitee_id": friend_id,
                "venue_id": venue_id,
                "source": "voice_agent",
            },
            simulation_time=datetime.utcnow(),
            user_id=friend_id,
        )
        
        return {"success": True, "friend_id": friend_id, "friend_name": friend_name}
    
    async def _execute_check_bookings(self, user_id: int) -> Dict[str, Any]:
        """Execute check bookings action."""
        query = select(Booking).where(
            Booking.user_id == user_id,
            Booking.status != "cancelled"
        ).order_by(Booking.booking_time)
        
        result = await self.db.execute(query)
        bookings = result.scalars().all()
        
        return {
            "bookings": [
                {
                    "id": b.id,
                    "venue_name": b.venue.name if b.venue else "Unknown",
                    "booking_time": b.booking_time.isoformat() if b.booking_time else None,
                    "party_size": b.party_size,
                    "status": b.status.value if hasattr(b.status, 'value') else str(b.status),
                    "confirmation_code": b.confirmation_code,
                }
                for b in bookings
            ]
        }
    
    async def _execute_check_availability(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Execute check availability action."""
        venue_id = params.get("venue_id")
        party_size = params.get("party_size", 2)
        
        query = select(Venue).where(Venue.id == venue_id)
        result = await self.db.execute(query)
        venue = result.scalar_one_or_none()
        
        if venue:
            available = venue.current_occupancy + party_size <= venue.capacity
            return {
                "venue_name": venue.name,
                "available": available,
                "capacity": venue.capacity,
                "current_occupancy": venue.current_occupancy,
            }
        
        return {"available": False, "error": "Venue not found"}

