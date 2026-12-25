"""Pydantic API schemas."""

from twiggy.schemas.auth import (
    AuthenticatedUserResponse,
    EvalTokenRequest,
    EvalTokenResponse,
    GoogleOAuthUrlResponse,
)
from twiggy.schemas.cart import (
    CartItemAddRequest,
    CartItemResponse,
    CartItemUpdateRequest,
    CartResponse,
    CartRestaurantSummary,
)
from twiggy.schemas.common import ErrorDetail, ErrorResponse, PaginationMeta
from twiggy.schemas.confirmation import (
    ConfirmOrderRequest,
    OrderPreviewRequest,
    OrderPreviewResponse,
    PreviewItemSummary,
)
from twiggy.schemas.dish import DishItem, RestaurantMenuResponse
from twiggy.schemas.genie import (
    ConversationDetailDTO,
    ConversationMessageDTO,
    ConversationSummaryDTO,
    GenieCatalogRecommendations,
    GenieChatRequest,
    GenieChatResponse,
    GenieToolCallRecord,
    GenieUsageStats,
)
from twiggy.schemas.group_cart import (
    GroupCartCreateRequest,
    GroupCartItemAddRequest,
    GroupCartItemResponse,
    GroupCartResponse,
)
from twiggy.schemas.mcp import (
    MCPCartOutput,
    MCPDishResult,
    MCPGetMenuOutput,
    MCPOrderOutput,
    MCPPreviewOrderOutput,
    MCPRestaurantResult,
    MCPSearchRestaurantsOutput,
    MCPTrackOrderOutput,
)
from twiggy.schemas.order import (
    OrderCancelRequest,
    OrderCreateRequest,
    OrderItemResponse,
    OrderListResponse,
    OrderResponse,
    OrderStatusEventResponse,
    OrderTrackResponse,
)
from twiggy.schemas.recommendations import (
    ContextualRecommendationsResponse,
    UsualFavoriteItem,
    WeatherSnapshot,
)
from twiggy.schemas.restaurant import (
    RestaurantDetailResponse,
    RestaurantListResponse,
    RestaurantSummary,
)
from twiggy.schemas.user import (
    UserAddressCreateRequest,
    UserAddressResponse,
    UserAddressUpdateRequest,
    UserProfileResponse,
    UserProfileUpdateRequest,
)

__all__ = [
    "AuthenticatedUserResponse",
    "CartItemAddRequest",
    "CartItemResponse",
    "CartItemUpdateRequest",
    "CartResponse",
    "CartRestaurantSummary",
    "ConfirmOrderRequest",
    "ConversationDetailDTO",
    "ConversationMessageDTO",
    "ConversationSummaryDTO",
    "ContextualRecommendationsResponse",
    "DishItem",
    "ErrorDetail",
    "ErrorResponse",
    "EvalTokenRequest",
    "EvalTokenResponse",
    "GenieCatalogRecommendations",
    "GenieChatRequest",
    "GenieChatResponse",
    "GenieToolCallRecord",
    "GenieUsageStats",
    "GoogleOAuthUrlResponse",
    "GroupCartCreateRequest",
    "GroupCartItemAddRequest",
    "GroupCartItemResponse",
    "GroupCartResponse",
    "MCPCartOutput",
    "MCPDishResult",
    "MCPGetMenuOutput",
    "MCPOrderOutput",
    "MCPPreviewOrderOutput",
    "MCPRestaurantResult",
    "MCPSearchRestaurantsOutput",
    "MCPTrackOrderOutput",
    "OrderCancelRequest",
    "OrderCreateRequest",
    "OrderItemResponse",
    "OrderListResponse",
    "OrderPreviewRequest",
    "OrderPreviewResponse",
    "OrderResponse",
    "OrderStatusEventResponse",
    "OrderTrackResponse",
    "PaginationMeta",
    "PreviewItemSummary",
    "RestaurantDetailResponse",
    "RestaurantListResponse",
    "RestaurantMenuResponse",
    "RestaurantSummary",
    "UserAddressCreateRequest",
    "UserAddressResponse",
    "UserAddressUpdateRequest",
    "UserProfileResponse",
    "UserProfileUpdateRequest",
    "UsualFavoriteItem",
    "WeatherSnapshot",
]
