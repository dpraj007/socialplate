'use client'

import { cn } from '@/lib/utils'
import type { ActionConfirmation } from '@/types/voice'
import { Check, X, Calendar, Users, MapPin, Utensils } from 'lucide-react'

interface VoiceConfirmationProps {
  confirmation: ActionConfirmation
  onConfirm: () => void
  onCancel: () => void
  className?: string
}

function getActionIcon(action: string) {
  switch (action) {
    case 'make_booking':
      return <Calendar className="w-6 h-6" />
    case 'send_invite':
      return <Users className="w-6 h-6" />
    case 'get_directions':
      return <MapPin className="w-6 h-6" />
    default:
      return <Utensils className="w-6 h-6" />
  }
}

function getActionLabel(action: string): string {
  switch (action) {
    case 'make_booking':
      return 'Make Reservation'
    case 'cancel_booking':
      return 'Cancel Booking'
    case 'send_invite':
      return 'Send Invitation'
    case 'get_directions':
      return 'Get Directions'
    default:
      return action.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
  }
}

export function VoiceConfirmation({
  confirmation,
  onConfirm,
  onCancel,
  className,
}: VoiceConfirmationProps) {
  const icon = getActionIcon(confirmation.action)
  const label = getActionLabel(confirmation.action)
  
  return (
    <div className={cn(
      'bg-white rounded-2xl shadow-lg border border-gray-100 p-4',
      className
    )}>
      {/* Header */}
      <div className="flex items-center gap-3 mb-4">
        <div className="p-2 rounded-full bg-orange-100 text-orange-600">
          {icon}
        </div>
        <div>
          <h3 className="font-semibold text-gray-900">{label}</h3>
          <p className="text-sm text-gray-500">Please confirm this action</p>
        </div>
      </div>
      
      {/* Details */}
      {confirmation.entities && confirmation.entities.length > 0 && (
        <div className="bg-gray-50 rounded-lg p-3 mb-4 space-y-2">
          {confirmation.entities.map((entity, index) => (
            <div key={index} className="flex justify-between text-sm">
              <span className="text-gray-500 capitalize">
                {entity.type.replace(/_/g, ' ')}:
              </span>
              <span className="font-medium text-gray-900">
                {String(entity.value)}
              </span>
            </div>
          ))}
        </div>
      )}
      
      {/* Prompt */}
      {confirmation.prompt && (
        <p className="text-sm text-gray-600 mb-4">
          {confirmation.prompt}
        </p>
      )}
      
      {/* Actions */}
      <div className="flex gap-3">
        <button
          onClick={onCancel}
          className="flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-xl border border-gray-200 text-gray-600 font-medium hover:bg-gray-50 transition-colors"
        >
          <X className="w-5 h-5" />
          Cancel
        </button>
        <button
          onClick={onConfirm}
          className="flex-1 flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-gradient-to-r from-violet-600 to-fuchsia-600 text-white font-medium hover:opacity-90 transition-opacity"
        >
          <Check className="w-5 h-5" />
          Confirm
        </button>
      </div>
    </div>
  )
}

