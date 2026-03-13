"""
WebSocket Consumer for Customer Defect Analysis
Handles real-time progress updates for customer defect operations
"""

import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer

logger = logging.getLogger(__name__)


class CustomerDefectTaskConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for customer defect task progress updates"""

    async def connect(self):
        """Handle WebSocket connection"""
        self.job_id = self.scope['url_route']['kwargs']['job_id']
        self.room_group_name = f'customer_defect_task_{self.job_id}'

        try:
            # Check if channel layer is available
            if self.channel_layer is None:
                logger.warning("Channel layer is not configured - accepting connection anyway")
                await self.accept()
                await self.send(text_data=json.dumps({
                    'type': 'warning',
                    'message': 'Real-time updates not available - channel layer not configured'
                }))
                return

            # Join room group
            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )

            await self.accept()
            logger.info(f"WebSocket connected for job: {self.job_id}")

            # Send initial connection message
            await self.send(text_data=json.dumps({
                'type': 'connection',
                'message': f'Connected to job {self.job_id}',
                'job_id': self.job_id
            }))
        except Exception as e:
            logger.error(f"Failed to connect WebSocket for job {self.job_id}: {str(e)}")

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        try:
            # Leave room group if channel layer is available
            if self.channel_layer is not None:
                await self.channel_layer.group_discard(
                    self.room_group_name,
                    self.channel_name
                )
            logger.info(f"WebSocket disconnected for job: {self.job_id}")
        except Exception as e:
            logger.error(f"Error during WebSocket disconnect for job {self.job_id}: {str(e)}")

    async def receive(self, text_data):
        """Handle messages from WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type', 'message')

            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'timestamp': text_data_json.get('timestamp')
                }))

        except json.JSONDecodeError:
            logger.error(f"Invalid JSON received: {text_data}")

    async def task_progress(self, event):
        """Handle task progress updates"""
        try:
            # Send message to WebSocket
            await self.send(text_data=json.dumps({
                'type': 'progress',
                'message': event['message'],
                'progress': event.get('progress'),
                'status': event.get('status', 'running'),
                'job_id': event['job_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send progress message: {str(e)}")

    async def task_complete(self, event):
        """Handle task completion"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'complete',
                'message': event['message'],
                'result': event.get('result'),
                'job_id': event['job_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send completion message: {str(e)}")

    async def task_error(self, event):
        """Handle task errors"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': event['message'],
                'error': event.get('error'),
                'job_id': event['job_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send error message: {str(e)}")

    async def analysis_report(self, event):
        """Handle analysis report"""
        try:
            logger.info(f"TaskConsumer received analysis_report for job {event['job_id']}")

            await self.send(text_data=json.dumps({
                'type': 'report',
                'report': event['report'],
                'job_id': event['job_id']
            }))
            logger.info(f"Sent report to WebSocket for job {event['job_id']}")
        except Exception as e:
            logger.error(f"Failed to send analysis report for job {event['job_id']}: {str(e)}", exc_info=True)


class CustomerDefectGeneralConsumer(AsyncWebsocketConsumer):
    """General WebSocket consumer for customer defect operations"""

    async def connect(self):
        """Handle WebSocket connection"""
        self.room_group_name = 'customer_defect_general'

        try:
            # Check if channel layer is available
            if self.channel_layer is None:
                logger.warning("Channel layer is not configured - accepting connection anyway")
                await self.accept()
                await self.send(text_data=json.dumps({
                    'type': 'warning',
                    'message': 'Real-time updates not available - channel layer not configured'
                }))
                return

            # Join room group
            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )

            await self.accept()
            logger.info("WebSocket connected to customer defect general channel")

            # Send initial connection message
            await self.send(text_data=json.dumps({
                'type': 'connection',
                'message': 'Connected to customer defect general channel'
            }))
        except Exception as e:
            logger.error(f"Failed to connect to general channel: {str(e)}")

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        try:
            # Leave room group if channel layer is available
            if self.channel_layer is not None:
                await self.channel_layer.group_discard(
                    self.room_group_name,
                    self.channel_name
                )
            logger.info("WebSocket disconnected from customer defect general channel")
        except Exception as e:
            logger.error(f"Error during WebSocket disconnect from general channel: {str(e)}")

    async def receive(self, text_data):
        """Handle messages from WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type', 'message')

            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'timestamp': text_data_json.get('timestamp')
                }))

        except json.JSONDecodeError:
            logger.error(f"Invalid JSON received: {text_data}")

    async def system_message(self, event):
        """Handle system-wide messages"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'system',
                'message': event['message']
            }))
        except Exception as e:
            logger.error(f"Failed to send system message: {str(e)}")
