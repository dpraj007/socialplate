"""
Intent Classification Service for Voice Agent.

This module handles intent classification and entity extraction
from natural language input for the voice agent system.
"""
from typing import Dict, Any, List, Optional, Tuple
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import re
import logging

logger = logging.getLogger(__name__)


class IntentCategory(str, Enum):
    """Main intent categories."""
    BOOKING = "booking"
    DISCOVERY = "discovery"
    SOCIAL = "social"
    NAVIGATION = "navigation"
    CONVERSATIONAL = "conversational"


class BookingIntent(str, Enum):
    """Booking-related intents."""
    MAKE_BOOKING = "make_booking"
    MODIFY_BOOKING = "modify_booking"
    CANCEL_BOOKING = "cancel_booking"
    CHECK_BOOKING = "check_booking"


class DiscoveryIntent(str, Enum):
    """Discovery-related intents."""
    GET_RECOMMENDATIONS = "get_recommendations"
    SEARCH_VENUE = "search_venue"
    VENUE_INFO = "venue_info"
    CHECK_AVAILABILITY = "check_availability"


class SocialIntent(str, Enum):
    """Social-related intents."""
    FIND_FRIENDS = "find_friends"
    SEND_INVITE = "send_invite"
    RESPOND_INVITE = "respond_invite"
    CHECK_INVITES = "check_invites"


class NavigationIntent(str, Enum):
    """Navigation-related intents."""
    GET_DIRECTIONS = "get_directions"


class ConversationalIntent(str, Enum):
    """Conversational intents."""
    GREETING = "greeting"
    THANKS = "thanks"
    HELP = "help"
    CONFIRM = "confirm"
    DENY = "deny"
    UNCLEAR = "unclear"


@dataclass
class Entity:
    """Extracted entity from text."""
    type: str
    value: Any
    raw_text: str
    confidence: float = 1.0


@dataclass
class ClassificationResult:
    """Result of intent classification."""
    intent: str
    category: IntentCategory
    confidence: float
    entities: List[Entity] = field(default_factory=list)
    requires_confirmation: bool = False
    ambiguous: bool = False
    alternative_intents: List[Tuple[str, float]] = field(default_factory=list)


class IntentClassifier:
    """
    Intent classifier for voice agent.
    
    Classifies natural language input into intents and extracts entities.
    Uses pattern matching and keyword detection for classification.
    """
    
    # Intent patterns for classification
    INTENT_PATTERNS = {
        # Booking intents
        BookingIntent.MAKE_BOOKING: [
            r'\b(book|reserve|make.*reservation|get.*table|table for)\b',
            r'\b(want to go|lets go|going to)\b.*\b(restaurant|place|venue)\b',
        ],
        BookingIntent.CANCEL_BOOKING: [
            r'\b(cancel|cancellation|cancel.*booking|cancel.*reservation)\b',
        ],
        BookingIntent.CHECK_BOOKING: [
            r'\b(my booking|my reservation|check.*booking|booking status)\b',
        ],
        BookingIntent.MODIFY_BOOKING: [
            r'\b(change|modify|update|reschedule).*\b(booking|reservation)\b',
        ],
        
        # Discovery intents
        DiscoveryIntent.GET_RECOMMENDATIONS: [
            r'\b(recommend|suggestion|what should|where should|good place|nice place)\b',
            r'\b(looking for|find.*restaurant|find.*place|hungry)\b',
        ],
        DiscoveryIntent.SEARCH_VENUE: [
            r'\b(search|find|look for|looking for)\b.*\b(restaurant|place|venue|cafe|bar)\b',
        ],
        DiscoveryIntent.VENUE_INFO: [
            r'\b(tell me about|info about|information on|what.*is.*like)\b',
            r'\b(hours|open|closed|menu|price)\b',
        ],
        DiscoveryIntent.CHECK_AVAILABILITY: [
            r'\b(available|availability|open|free|slot)\b',
        ],
        
        # Social intents
        SocialIntent.FIND_FRIENDS: [
            r'\b(who.*going|friends.*going|anyone.*interested|who.*interested)\b',
            r'\b(find.*friends|check.*friends|friends at)\b',
        ],
        SocialIntent.SEND_INVITE: [
            r'\b(invite|ask.*join|bring.*along|send.*invite)\b',
        ],
        SocialIntent.RESPOND_INVITE: [
            r'\b(accept|decline|respond.*invite|invitation)\b',
        ],
        SocialIntent.CHECK_INVITES: [
            r'\b(my invites|pending invites|check invites|invitation)\b',
        ],
        
        # Navigation intents
        NavigationIntent.GET_DIRECTIONS: [
            r'\b(directions|how.*get.*there|navigate|route|way to)\b',
            r'\b(where.*is|location|address)\b',
        ],
        
        # Conversational intents
        ConversationalIntent.GREETING: [
            r'\b(hi|hello|hey|good morning|good afternoon|good evening)\b',
        ],
        ConversationalIntent.THANKS: [
            r'\b(thank|thanks|appreciate|grateful)\b',
        ],
        ConversationalIntent.HELP: [
            r'\b(help|assist|what can you|how do i)\b',
        ],
        ConversationalIntent.CONFIRM: [
            r'\b(yes|yeah|yep|sure|ok|okay|confirm|correct|right|absolutely)\b',
        ],
        ConversationalIntent.DENY: [
            r'\b(no|nope|nah|cancel|stop|never mind|forget it)\b',
        ],
    }
    
    # Entity extraction patterns
    ENTITY_PATTERNS = {
        'venue_name': [
            r"(?:at|to|called|named)\s+['\"]?([A-Za-z][A-Za-z\s'&]+?)['\"]?(?:\s|$|,|\.)",
            r"(?:book|reserve|go to)\s+['\"]?([A-Za-z][A-Za-z\s'&]+?)['\"]?(?:\s|$|,|\.)",
        ],
        'person_name': [
            r"(?:invite|with|bring)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
        ],
        'party_size': [
            r'(?:for|party of|table for)\s*(\d+)',
            r'(\d+)\s*(?:people|persons|guests)',
        ],
        'date_time': [
            r'(tonight|tomorrow|this evening|this afternoon)',
            r'(at\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)',
            r'(\d{1,2}(?::\d{2})?\s*(?:am|pm|o\'clock))',
        ],
        'cuisine_type': [
            r'\b(italian|chinese|japanese|mexican|indian|thai|french|american|korean|vietnamese|mediterranean|greek|spanish)\b',
        ],
        'price_range': [
            r'\b(cheap|affordable|budget|moderate|expensive|fancy|upscale|fine dining)\b',
            r'(\$+)',
        ],
    }
    
    # Actions requiring confirmation
    CONFIRMATION_REQUIRED = {
        BookingIntent.MAKE_BOOKING,
        BookingIntent.CANCEL_BOOKING,
        SocialIntent.SEND_INVITE,
    }
    
    def __init__(self):
        """Initialize the intent classifier."""
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile regex patterns for efficiency."""
        self._intent_patterns = {}
        for intent, patterns in self.INTENT_PATTERNS.items():
            self._intent_patterns[intent] = [
                re.compile(p, re.IGNORECASE) for p in patterns
            ]
        
        self._entity_patterns = {}
        for entity_type, patterns in self.ENTITY_PATTERNS.items():
            self._entity_patterns[entity_type] = [
                re.compile(p, re.IGNORECASE) for p in patterns
            ]
    
    def classify(
        self,
        text: str,
        context: Optional[Dict[str, Any]] = None
    ) -> ClassificationResult:
        """
        Classify the intent of the given text.
        
        Args:
            text: Input text to classify
            context: Optional context from conversation history
            
        Returns:
            ClassificationResult with intent, entities, and metadata
        """
        text = text.strip().lower()
        
        if not text:
            return ClassificationResult(
                intent=ConversationalIntent.UNCLEAR.value,
                category=IntentCategory.CONVERSATIONAL,
                confidence=0.0,
                ambiguous=True,
            )
        
        # Score each intent
        intent_scores: Dict[str, float] = {}
        for intent, patterns in self._intent_patterns.items():
            score = 0.0
            for pattern in patterns:
                if pattern.search(text):
                    score += 1.0
            if score > 0:
                intent_scores[intent] = score / len(patterns)
        
        # Get best match
        if not intent_scores:
            return ClassificationResult(
                intent=ConversationalIntent.UNCLEAR.value,
                category=IntentCategory.CONVERSATIONAL,
                confidence=0.3,
                ambiguous=True,
            )
        
        sorted_intents = sorted(intent_scores.items(), key=lambda x: x[1], reverse=True)
        best_intent, best_score = sorted_intents[0]
        
        # Determine category
        category = self._get_category(best_intent)
        
        # Check for ambiguity
        ambiguous = len(sorted_intents) > 1 and sorted_intents[1][1] > best_score * 0.8
        
        # Extract entities
        entities = self._extract_entities(text)
        
        # Determine if confirmation is required
        requires_confirmation = best_intent in self.CONFIRMATION_REQUIRED
        
        # Get alternative intents
        alternatives = [(str(i), s) for i, s in sorted_intents[1:3]]
        
        return ClassificationResult(
            intent=str(best_intent.value) if hasattr(best_intent, 'value') else str(best_intent),
            category=category,
            confidence=min(best_score, 1.0),
            entities=entities,
            requires_confirmation=requires_confirmation,
            ambiguous=ambiguous,
            alternative_intents=alternatives,
        )
    
    def _get_category(self, intent) -> IntentCategory:
        """Get the category for an intent."""
        if isinstance(intent, BookingIntent):
            return IntentCategory.BOOKING
        elif isinstance(intent, DiscoveryIntent):
            return IntentCategory.DISCOVERY
        elif isinstance(intent, SocialIntent):
            return IntentCategory.SOCIAL
        elif isinstance(intent, NavigationIntent):
            return IntentCategory.NAVIGATION
        else:
            return IntentCategory.CONVERSATIONAL
    
    def _extract_entities(self, text: str) -> List[Entity]:
        """Extract entities from text."""
        entities = []
        
        for entity_type, patterns in self._entity_patterns.items():
            for pattern in patterns:
                matches = pattern.findall(text)
                for match in matches:
                    # Parse and normalize the entity value
                    value = self._normalize_entity(entity_type, match)
                    entities.append(Entity(
                        type=entity_type,
                        value=value,
                        raw_text=match,
                        confidence=0.8,
                    ))
        
        return entities
    
    def _normalize_entity(self, entity_type: str, raw_value: str) -> Any:
        """Normalize an entity value based on its type."""
        if entity_type == 'party_size':
            try:
                return int(raw_value)
            except ValueError:
                return 2  # Default
        
        elif entity_type == 'date_time':
            return self._parse_datetime(raw_value)
        
        elif entity_type == 'price_range':
            return self._parse_price_range(raw_value)
        
        else:
            return raw_value.strip()
    
    def _parse_datetime(self, text: str) -> Optional[datetime]:
        """Parse a datetime expression."""
        now = datetime.now()
        text = text.lower().strip()
        
        if 'tonight' in text:
            return now.replace(hour=19, minute=0, second=0, microsecond=0)
        elif 'tomorrow' in text:
            return (now + timedelta(days=1)).replace(hour=19, minute=0, second=0, microsecond=0)
        elif 'this evening' in text:
            return now.replace(hour=18, minute=0, second=0, microsecond=0)
        elif 'this afternoon' in text:
            return now.replace(hour=14, minute=0, second=0, microsecond=0)
        
        # Try to parse time
        time_match = re.search(r'(\d{1,2})(?::(\d{2}))?\s*(am|pm)?', text)
        if time_match:
            hour = int(time_match.group(1))
            minute = int(time_match.group(2)) if time_match.group(2) else 0
            period = time_match.group(3)
            
            if period == 'pm' and hour < 12:
                hour += 12
            elif period == 'am' and hour == 12:
                hour = 0
            
            return now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        
        return None
    
    def _parse_price_range(self, text: str) -> Tuple[int, int]:
        """Parse a price range expression."""
        text = text.lower().strip()
        
        if text.count('$') >= 3 or 'expensive' in text or 'fancy' in text or 'fine dining' in text:
            return (3, 4)
        elif text.count('$') == 2 or 'moderate' in text:
            return (2, 3)
        elif text.count('$') == 1 or 'cheap' in text or 'budget' in text or 'affordable' in text:
            return (1, 2)
        
        return (1, 4)  # Default: all price ranges
    
    def get_missing_entities(
        self,
        intent: str,
        entities: List[Entity]
    ) -> List[str]:
        """
        Get list of entities required for an intent that are missing.
        
        Args:
            intent: The classified intent
            entities: List of extracted entities
            
        Returns:
            List of missing entity type names
        """
        # Define required entities for each intent
        required = {
            BookingIntent.MAKE_BOOKING.value: ['venue_name'],
            SocialIntent.SEND_INVITE.value: ['person_name'],
            NavigationIntent.GET_DIRECTIONS.value: ['venue_name'],
        }
        
        required_for_intent = required.get(intent, [])
        extracted_types = {e.type for e in entities}
        
        return [r for r in required_for_intent if r not in extracted_types]


# Singleton instance
_intent_classifier: Optional[IntentClassifier] = None


def get_intent_classifier() -> IntentClassifier:
    """Get the singleton intent classifier instance."""
    global _intent_classifier
    if _intent_classifier is None:
        _intent_classifier = IntentClassifier()
    return _intent_classifier

